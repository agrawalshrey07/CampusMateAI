import asyncio
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pymupdf

from app.api.v1.deps import get_gemini_service
from app.api.v1.endpoints.notices import (
    get_notice_fetcher_service,
    get_notice_repository,
    get_pdf_reader_service,
)
from app.core.config import Settings
from app.db.database import DatabaseManager
from app.db.deadline_repository import DeadlineRepository, compute_deadline_status
from app.db.notice_repository import NoticeRepository
from app.main import app
from app.models.deadline import ExtractedDeadline
from app.models.notice import NoticeRecord
from app.services.deadline_extractor import DeadlineExtractorService
from app.services.gemini_service import GeminiService
from app.services.notice_fetcher import NoticeFetcherService
from app.services.notice_sync import NoticeSyncService
from app.services.pdf_reader import PDFReaderService

BASE_URL = "https://web.mitsgwalior.in/"
EMPTY_RSS = '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>Empty</title></channel></rss>'


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


def _build_rss(items_xml: str, category: str = "Academic") -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<rss version="2.0"><channel><title>{category}</title>{items_xml}</channel></rss>'
    )


def test_deadline_status_calculation() -> None:
    today = date(2026, 12, 17)

    assert compute_deadline_status(date(2026, 12, 16), today=today, due_soon_days=7) == ("Expired", -1)
    assert compute_deadline_status(date(2026, 12, 17), today=today, due_soon_days=7) == ("Due Soon", 0)
    assert compute_deadline_status(date(2026, 12, 24), today=today, due_soon_days=7) == ("Due Soon", 7)
    assert compute_deadline_status(date(2026, 12, 25), today=today, due_soon_days=7) == ("Upcoming", 8)


def test_gemini_deadline_extraction_validates_against_text_and_rejects_false_dates() -> None:
    notice = NoticeRecord(
        id="n-mixed",
        title="Exam Form Submission Notice No. 236, Dated 09.12.2026",
        published_date=datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc),
        category="Examination",
        link="https://web.mitsgwalior.in/exam/form-236",
        extracted_pdf_text=(
            "Notice No. 236, Dated 09.12.2026\n"
            "Last date for submission of exam form without late fee is 24.12.2026.\n"
            "Major Evaluation Examination scheduled on 15.01.2027.\n"
            "Workshop organized on 18.01.2027."
        ),
    )

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        # Simulate Gemini returning a mix of genuine, hallucinated, publication, and exam dates.
        candidates_json = json.dumps(
            [
                {
                    "title": "Exam Form Submission (Without Late Fee)",
                    "due_date": "2026-12-24",
                    "description": "Submit exam form without late fee.",
                    "evidence_quote": "Last date for submission of exam form without late fee is 24.12.2026.",
                },
                {
                    "title": "Hallucinated Extended Deadline",
                    "due_date": "2026-12-31",
                    "description": "Invented date not present in notice.",
                    "evidence_quote": "Last date extended to 31.12.2026",
                },
                {
                    "title": "Notice Publication Date",
                    "due_date": "2026-12-09",
                    "description": "Notice issue date.",
                    "evidence_quote": "Notice No. 236, Dated 09.12.2026",
                },
                {
                    "title": "Major Exam Date",
                    "due_date": "2027-01-15",
                    "description": "Exam date.",
                    "evidence_quote": "Major Evaluation Examination scheduled on 15.01.2027.",
                },
            ]
        )
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": candidates_json}]}}]},
        )

    async def run_test():
        async with httpx.AsyncClient(transport=httpx.MockTransport(gemini_handler)) as client:
            gemini = GeminiService(Settings(gemini_api_key="real-key"), client=client)
            extractor = DeadlineExtractorService(gemini_service=gemini)
            return await extractor.extract_deadlines(notice)

    extracted = asyncio.run(run_test())
    assert len(extracted) == 1
    assert extracted[0].title == "Exam Form Submission (Without Late Fee)"
    assert extracted[0].due_date == date(2026, 12, 24)
    assert extracted[0].extraction_source == "gemini"


def test_deadline_extractor_skips_non_deadline_notices_and_falls_back_on_error() -> None:
    gemini_calls = 0

    def failing_gemini(request: httpx.Request) -> httpx.Response:
        nonlocal gemini_calls
        gemini_calls += 1
        return httpx.Response(503, json={"error": {"message": "Unavailable"}})

    timetable_notice = NoticeRecord(
        id="n-tt",
        title="Revised III Semester Timetable",
        published_date=datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
        category="Examination",
        extracted_pdf_text="Notice Dated 10.12.2026. Examination scheduled on 25.12.2026.",
    )
    event_notice = NoticeRecord(
        id="n-evt",
        title="Workshop on Quantum Electronics",
        published_date=datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
        category="Events",
        extracted_pdf_text="Workshop organized on 28.12.2026 at MITS Gwalior.",
    )
    fee_notice = NoticeRecord(
        id="n-fee",
        title="Payment of Academic Fees Session Jan - June 2027",
        published_date=datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc),
        category="Academic",
        extracted_pdf_text="Last date for academic fee payment is 22 December 2026.",
    )

    async def run_test():
        async with httpx.AsyncClient(transport=httpx.MockTransport(failing_gemini)) as client:
            gemini = GeminiService(Settings(gemini_api_key="real-key"), client=client)
            extractor = DeadlineExtractorService(gemini_service=gemini)
            r_tt = await extractor.extract_deadlines(timetable_notice)
            r_evt = await extractor.extract_deadlines(event_notice)
            r_fee = await extractor.extract_deadlines(fee_notice)
            return r_tt, r_evt, r_fee

    r_tt, r_evt, r_fee = asyncio.run(run_test())

    assert r_tt == []
    assert r_evt == []
    # Gemini was only called once (for fee_notice), never for timetable/event notices
    assert gemini_calls == 1
    # Rule fallback still extracted the genuine fee deadline cleanly
    assert len(r_fee) == 1
    assert r_fee[0].due_date == date(2026, 12, 22)
    assert r_fee[0].extraction_source == "rule"


def test_sync_extracts_updates_skips_unchanged_and_prevents_duplicate_deadlines(tmp_path: Path) -> None:
    pdf_v1 = _make_pdf_bytes("Last date for scholarship application submission is 24.12.2026.")
    pdf_v2 = _make_pdf_bytes("Extended last date for scholarship application submission is 30.12.2026.")
    phase = {"step": 1, "gemini_calls": 0}

    def site_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/images/sch.pdf":
            body = pdf_v1 if phase["step"] in {1, 2} else pdf_v2
            etag = '"v1"' if phase["step"] in {1, 2} else '"v2"'
            return httpx.Response(200, content=body, headers={"content-type": "application/pdf", "etag": etag})
        if request.url.path == "/all-scholarship":
            desc = (
                '<a href="/images/sch.pdf">View</a>'
                if phase["step"] in {1, 2}
                else '<p>Extended deadline notice.</p><a href="/images/sch.pdf">View</a>'
            )
            return httpx.Response(
                200,
                text=_build_rss(
                    f"""
                    <item>
                      <title>Post Matric Scholarship Application</title>
                      <link>https://web.mitsgwalior.in/all-scholarship/pms</link>
                      <description><![CDATA[{desc}]]></description>
                      <category>Scholarship</category>
                      <pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """,
                    "Scholarship",
                ),
            )
        return httpx.Response(200, text=EMPTY_RSS)

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        phase["gemini_calls"] += 1
        due = "2026-12-24" if phase["step"] in {1, 2} else "2026-12-30"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        [
                                            {
                                                "title": "Post Matric Scholarship Submission",
                                                "due_date": due,
                                                "description": "Submit scholarship form.",
                                                "evidence_quote": f"submission is {due[-2:]}.12.2026",
                                            }
                                        ]
                                    )
                                }
                            ]
                        }
                    }
                ]
            },
        )

    async def run_test():
        async with (
            httpx.AsyncClient(transport=httpx.MockTransport(site_handler)) as site_client,
            httpx.AsyncClient(transport=httpx.MockTransport(gemini_handler)) as gemini_client,
        ):
            settings = Settings(college_notice_base_url=BASE_URL, gemini_api_key="real-key")
            db = DatabaseManager(tmp_path / "deadlines_sync.db")
            notice_repo = NoticeRepository(db)
            deadline_repo = DeadlineRepository(db, due_soon_days=7)
            extractor = DeadlineExtractorService(
                gemini_service=GeminiService(settings, client=gemini_client)
            )
            sync_service = NoticeSyncService(
                fetcher=NoticeFetcherService(settings, client=site_client),
                pdf_reader=PDFReaderService(settings=settings, cache_dir=tmp_path / "cache", client=site_client),
                repository=notice_repo,
                deadline_extractor=extractor,
                deadline_repository=deadline_repo,
            )

            # Sync 1: New notice extracts deadline 2026-12-24
            r1 = await sync_service.sync_notices()
            calls_1 = phase["gemini_calls"]
            items_1, total_1 = deadline_repo.list_deadlines(today=date(2026, 12, 17))

            # Sync 2: Unchanged notice must NOT re-run Gemini deadline extraction
            phase["step"] = 2
            r2 = await sync_service.sync_notices()
            calls_2 = phase["gemini_calls"]

            # Sync 3: Updated notice + PDF replaces old deadline with 2026-12-30
            phase["step"] = 3
            r3 = await sync_service.sync_notices()
            calls_3 = phase["gemini_calls"]
            items_3, total_3 = deadline_repo.list_deadlines(today=date(2026, 12, 17))

            # Also verify duplicate prevention if another notice produces identical (due_date, title)
            dup_notice = NoticeRecord(
                id="other-notice",
                title="Cross-posted Scholarship Notice",
                link="https://web.mitsgwalior.in/academic/pms-copy",
                category="Academic",
                content_hash="h-dup",
            )
            notice_repo.insert_notice(dup_notice)
            saved_dup = deadline_repo.save_deadlines_for_notice(
                dup_notice,
                [
                    ExtractedDeadline(
                        title="Post Matric Scholarship Submission",
                        due_date=date(2026, 12, 30),
                        description="Duplicate cross-post",
                    )
                ],
            )
            _, total_after_dup = deadline_repo.list_deadlines(today=date(2026, 12, 17))

            return r1, calls_1, items_1, total_1, r2, calls_2, r3, calls_3, items_3, total_3, saved_dup, total_after_dup

    r1, calls_1, items_1, total_1, r2, calls_2, r3, calls_3, items_3, total_3, saved_dup, total_after_dup = asyncio.run(
        run_test()
    )

    assert r1.deadlines_extracted == 1
    assert calls_1 == 1
    assert total_1 == 1
    assert items_1[0].due_date == date(2026, 12, 24)

    assert r2.unchanged == 1
    assert r2.deadlines_extracted == 0
    assert calls_2 == 1  # Never re-processed unchanged notice

    assert r3.updated == 1
    assert r3.deadlines_extracted == 1
    assert calls_3 == 2
    assert total_3 == 1
    assert items_3[0].due_date == date(2026, 12, 30)

    assert saved_dup == 0
    assert total_after_dup == 1


def test_deadlines_api_filters_pagination_and_statuses(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "deadlines_api.db")
    notice_repo = NoticeRepository(db)
    deadline_repo = DeadlineRepository(db, due_soon_days=7)

    today = datetime.now().date()
    due_soon_day = today + timedelta(days=3)
    upcoming_day = today + timedelta(days=15)
    expired_day = today - timedelta(days=4)

    notice_records = [
        NoticeRecord(
            id="n-acad",
            title="Academic Fee Payment Circular",
            published_date=datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc),
            category="Academic",
            link="https://web.mitsgwalior.in/academic/fee",
            source_url="https://web.mitsgwalior.in/academic/fee",
            pdf_urls=["https://web.mitsgwalior.in/images/fee.pdf"],
            has_pdf=True,
            extracted_pdf_text=f"Last date for academic fee submission is {due_soon_day.isoformat()}.",
            pdf_extraction_status="extracted",
            content_hash="hash-acad",
        ),
        NoticeRecord(
            id="n-exam",
            title="Exam Form Registration Notice",
            published_date=datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc),
            category="Examination",
            link="https://web.mitsgwalior.in/exam/reg",
            source_url="https://web.mitsgwalior.in/exam/reg",
            pdf_urls=["https://web.mitsgwalior.in/images/exam.pdf"],
            has_pdf=True,
            extracted_pdf_text=f"Deadline for exam form submission is {upcoming_day.isoformat()}.",
            pdf_extraction_status="extracted",
            content_hash="hash-exam",
        ),
        NoticeRecord(
            id="n-tnd",
            title="Tender Quotation Notice",
            published_date=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
            category="Tenders",
            link="https://web.mitsgwalior.in/all-tenders/t1",
            source_url="https://web.mitsgwalior.in/all-tenders/t1",
            extracted_pdf_text=f"Last date for quotation submission is {expired_day.isoformat()}.",
            pdf_extraction_status="extracted",
            content_hash="hash-tnd",
        ),
    ]
    for rec in notice_records:
        notice_repo.insert_notice(rec)

    def empty_site_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=EMPTY_RSS)

    mock_site_client = httpx.AsyncClient(transport=httpx.MockTransport(empty_site_handler))
    settings = Settings(college_notice_base_url=BASE_URL, gemini_api_key="")

    app.dependency_overrides[get_notice_repository] = lambda: notice_repo
    app.dependency_overrides[get_notice_fetcher_service] = lambda: NoticeFetcherService(
        settings, client=mock_site_client
    )
    app.dependency_overrides[get_pdf_reader_service] = lambda: PDFReaderService(
        settings=settings, cache_dir=tmp_path / "cache", client=mock_site_client
    )
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(settings)

    try:
        client = TestClient(app)

        # GET /api/v1/deadlines is strictly read-only: before extraction, unprocessed notices remain untouched
        pre_resp = client.get("/api/v1/deadlines")
        assert pre_resp.status_code == 200
        assert pre_resp.json()["total"] == 0
        assert deadline_repo.count_unprocessed_notices() == 3

        # Trigger explicit deadline extraction from persisted notices (no RSS/PDF network calls)
        extract_resp = client.post("/api/v1/deadlines/extract")
        assert extract_resp.status_code == 200
        extract_data = extract_resp.json()
        assert extract_data["status"] == "ok"
        assert extract_data["notices_processed"] == 3
        assert extract_data["deadlines_extracted"] == 3

        all_resp = client.get("/api/v1/deadlines")
        assert all_resp.status_code == 200
        all_data = all_resp.json()
        assert all_data["status"] == "ok"
        assert all_data["total"] == 3
        assert [item["status"] for item in all_data["items"]] == ["Due Soon", "Upcoming", "Expired"]

        first_item = all_data["items"][0]
        assert first_item["title"] == "Academic Fee Payment Circular"
        assert first_item["due_date"] == due_soon_day.isoformat()
        assert first_item["category"] == "Academic"
        assert first_item["source_url"] == "https://web.mitsgwalior.in/academic/fee"
        assert first_item["pdf_urls"] == ["https://web.mitsgwalior.in/images/fee.pdf"]

        # Category filter with frontend alias ("Academics" -> "Academic")
        acad_resp = client.get("/api/v1/deadlines?category=Academics")
        assert acad_resp.status_code == 200
        assert acad_resp.json()["total"] == 1
        assert acad_resp.json()["items"][0]["notice_id"] == "n-acad"

        # Status filters (case-insensitive)
        due_soon_resp = client.get("/api/v1/deadlines?status=due+soon")
        assert due_soon_resp.status_code == 200
        assert due_soon_resp.json()["total"] == 1

        upcoming_resp = client.get("/api/v1/deadlines?status=Upcoming")
        assert upcoming_resp.status_code == 200
        assert upcoming_resp.json()["total"] == 1
        assert upcoming_resp.json()["items"][0]["notice_id"] == "n-exam"

        expired_resp = client.get("/api/v1/deadlines?status=expired")
        assert expired_resp.status_code == 200
        assert expired_resp.json()["total"] == 1
        assert expired_resp.json()["items"][0]["notice_id"] == "n-tnd"

        # Limit & offset pagination
        page_1 = client.get("/api/v1/deadlines?limit=2&offset=0").json()
        page_2 = client.get("/api/v1/deadlines?limit=2&offset=2").json()
        assert page_1["total"] == 3
        assert len(page_1["items"]) == 2
        assert page_2["total"] == 3
        assert len(page_2["items"]) == 1

        # Invalid status returns 400
        bad_status = client.get("/api/v1/deadlines?status=unknown")
        assert bad_status.status_code == 400

        # Ensure unprocessed count is now 0 so subsequent calls skip extraction
        assert deadline_repo.count_unprocessed_notices() == 0
    finally:
        app.dependency_overrides.clear()
        asyncio.run(mock_site_client.aclose())


def test_cross_notice_deduplication_preserves_distinct_same_day_deadlines(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "cross_dedupe.db")
    notice_repo = NoticeRepository(db)
    deadline_repo = DeadlineRepository(db, due_soon_days=7)

    events_notice = NoticeRecord(
        id="n-events",
        title="5th International Student Conference on Multidisciplinary and Current Technical Research (ISCMCTR - 2027)",
        published_date=datetime(2026, 12, 17, 11, 13, 36, tzinfo=timezone.utc),
        category="Events",
        link="https://web.mitsgwalior.in/all-events/iscmctr-2027",
        source_url="https://web.mitsgwalior.in/all-events/iscmctr-2027",
        content_hash="h-evt",
    )
    notif_notice = NoticeRecord(
        id="n-notif",
        title="5th International Student Conference on Multidisciplinary and Current Technical Research (ISCMCTR - 2027)",
        published_date=datetime(2026, 12, 17, 11, 14, 7, tzinfo=timezone.utc),
        category="Notifications",
        link="https://web.mitsgwalior.in/notifications/iscmctr-2027",
        source_url="https://web.mitsgwalior.in/notifications/iscmctr-2027",
        content_hash="h-notif",
    )
    fee_notice = NoticeRecord(
        id="n-fee",
        title="Payment of Academic Fees || Session Jan - June 2027",
        published_date=datetime(2026, 12, 11, 10, 1, 53, tzinfo=timezone.utc),
        category="Academic",
        link="https://web.mitsgwalior.in/academic/fee-2027",
        source_url="https://web.mitsgwalior.in/academic/fee-2027",
        content_hash="h-fee",
    )
    tender_photo = NoticeRecord(
        id="n-t-photo",
        title="Tender for photography and videography services (last date 16.11.2026)",
        published_date=datetime(2026, 10, 28, 12, 48, 43, tzinfo=timezone.utc),
        category="Tenders",
        link="https://web.mitsgwalior.in/all-tenders/photo",
        source_url="https://web.mitsgwalior.in/all-tenders/photo",
        content_hash="h-tp",
    )
    tender_tent = NoticeRecord(
        id="n-t-tent",
        title="Tender document for tent and related items ( last date 16.11.2026)",
        published_date=datetime(2026, 10, 28, 12, 46, 54, tzinfo=timezone.utc),
        category="Tenders",
        link="https://web.mitsgwalior.in/all-tenders/tent",
        source_url="https://web.mitsgwalior.in/all-tenders/tent",
        content_hash="h-tt",
    )
    for rec in [events_notice, notif_notice, fee_notice, tender_photo, tender_tent]:
        notice_repo.insert_notice(rec)

    # Save Events notice first, then Notifications cross-post with slightly different Gemini title
    assert (
        deadline_repo.save_deadlines_for_notice(
            events_notice,
            [
                ExtractedDeadline(
                    title="Paper Submission Deadline",
                    due_date=date(2027, 1, 30),
                    description="Submit paper for ISCMCTR-2027.",
                    extraction_source="gemini",
                )
            ],
        )
        == 1
    )
    assert (
        deadline_repo.save_deadlines_for_notice(
            notif_notice,
            [
                ExtractedDeadline(
                    title="Paper Submission Deadline for ISCMCTR - 2027",
                    due_date=date(2027, 1, 30),
                    description="Last date to submit research papers for ISCMCTR-2027.",
                    extraction_source="gemini",
                )
            ],
        )
        == 0
    )

    # Same-date genuinely different Academic Fee deadline MUST NOT be merged
    assert (
        deadline_repo.save_deadlines_for_notice(
            fee_notice,
            [
                ExtractedDeadline(
                    title="Payment of Academic Fees || Session Jan - June 2027",
                    due_date=date(2027, 1, 30),
                    description="Last date for academic fee payment.",
                    extraction_source="rule",
                )
            ],
        )
        == 1
    )

    # Two different Tenders on the same date MUST NOT be merged
    assert (
        deadline_repo.save_deadlines_for_notice(
            tender_photo,
            [
                ExtractedDeadline(
                    title="Tender Submission for photography and videography services",
                    due_date=date(2026, 11, 16),
                    description="Submit photography tender.",
                    extraction_source="gemini",
                )
            ],
        )
        == 1
    )
    assert (
        deadline_repo.save_deadlines_for_notice(
            tender_tent,
            [
                ExtractedDeadline(
                    title="Tender submission for tent and related items",
                    due_date=date(2026, 11, 16),
                    description="Submit tent tender.",
                    extraction_source="gemini",
                )
            ],
        )
        == 1
    )

    items, total = deadline_repo.list_deadlines(today=date(2026, 12, 17))
    assert total == 4
    iscmctr_items = [item for item in items if "Paper Submission" in item.title]
    assert len(iscmctr_items) == 1
    assert iscmctr_items[0].category == "Events"
    assert iscmctr_items[0].source_url == "https://web.mitsgwalior.in/all-events/iscmctr-2027"


def test_deduplicate_existing_deadlines_cleans_legacy_duplicates_keeping_primary_source(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "legacy_dups.db")
    notice_repo = NoticeRepository(db)
    deadline_repo = DeadlineRepository(db, due_soon_days=7)

    events_notice = NoticeRecord(
        id="n-events",
        title="ISCMCTR - 2027",
        published_date=datetime(2026, 12, 17, 11, 13, 36, tzinfo=timezone.utc),
        category="Events",
        link="https://web.mitsgwalior.in/all-events/iscmctr-2027",
        source_url="https://web.mitsgwalior.in/all-events/iscmctr-2027",
        content_hash="h1",
    )
    notif_notice = NoticeRecord(
        id="n-notif",
        title="ISCMCTR - 2027",
        published_date=datetime(2026, 12, 17, 11, 14, 7, tzinfo=timezone.utc),
        category="Notifications",
        link="https://web.mitsgwalior.in/notifications/iscmctr-2027",
        source_url="https://web.mitsgwalior.in/notifications/iscmctr-2027",
        content_hash="h2",
    )
    notice_repo.insert_notice(events_notice)
    notice_repo.insert_notice(notif_notice)

    # Simulate legacy pre-fix duplicate rows directly in SQLite
    now_iso = "2026-12-17T12:00:00+00:00"
    with db.connection() as conn:
        conn.execute(
            """
            INSERT INTO deadlines VALUES (
                'd-notif', 'n-notif', 'Paper Submission Deadline for ISCMCTR - 2027',
                '2027-01-30', 'Notifications', 'Submit papers',
                'https://web.mitsgwalior.in/notifications/iscmctr-2027', '[]',
                'k-notif', 'gemini', ?, ?
            )
            """,
            (now_iso, now_iso),
        )
        conn.execute(
            """
            INSERT INTO deadlines VALUES (
                'd-events', 'n-events', 'Paper Submission Deadline',
                '2027-01-30', 'Events', 'Submit papers',
                'https://web.mitsgwalior.in/all-events/iscmctr-2027', '[]',
                'k-events', 'gemini', ?, ?
            )
            """,
            (now_iso, now_iso),
        )

    removed = deadline_repo.deduplicate_existing_deadlines()
    assert removed == 1

    items, total = deadline_repo.list_deadlines(today=date(2026, 12, 17))
    assert total == 1
    assert items[0].id == "d-events"
    assert items[0].category == "Events"
    assert items[0].source_url == "https://web.mitsgwalior.in/all-events/iscmctr-2027"


def test_get_deadlines_is_fast_read_only_and_supports_background_extract(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "fast_get.db")
    notice_repo = NoticeRepository(db)
    deadline_repo = DeadlineRepository(db, due_soon_days=7)

    gemini_calls = 0

    def counting_gemini(request: httpx.Request) -> httpx.Response:
        nonlocal gemini_calls
        gemini_calls += 1
        return httpx.Response(503, json={"error": {"message": "Skip"}})

    notice_repo.insert_notice(
        NoticeRecord(
            id="n-unprocessed",
            title="Scholarship Form Deadline",
            published_date=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            category="Scholarship",
            link="https://web.mitsgwalior.in/all-scholarship/s1",
            extracted_pdf_text="Last date to apply for scholarship is 28.12.2026.",
            content_hash="h-s1",
        )
    )

    mock_site_client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=EMPTY_RSS)))
    mock_gemini_client = httpx.AsyncClient(transport=httpx.MockTransport(counting_gemini))
    settings = Settings(college_notice_base_url=BASE_URL, gemini_api_key="real-key")

    app.dependency_overrides[get_notice_repository] = lambda: notice_repo
    app.dependency_overrides[get_notice_fetcher_service] = lambda: NoticeFetcherService(
        settings, client=mock_site_client
    )
    app.dependency_overrides[get_pdf_reader_service] = lambda: PDFReaderService(
        settings=settings, cache_dir=tmp_path / "cache", client=mock_site_client
    )
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(settings, client=mock_gemini_client)

    try:
        client = TestClient(app)

        # GET must NOT call Gemini or process unprocessed notices
        get_resp = client.get("/api/v1/deadlines")
        assert get_resp.status_code == 200
        assert get_resp.json()["total"] == 0
        assert gemini_calls == 0
        assert deadline_repo.count_unprocessed_notices() == 1

        # Background extraction processes pending notices
        bg_resp = client.post("/api/v1/deadlines/extract?background=true")
        assert bg_resp.status_code == 200
        assert bg_resp.json()["status"] == "accepted"

        # Subsequent GET returns extracted deadline immediately without extra Gemini calls
        after_resp = client.get("/api/v1/deadlines")
        assert after_resp.status_code == 200
        assert after_resp.json()["total"] == 1
        assert after_resp.json()["items"][0]["due_date"] == "2026-12-28"
        assert gemini_calls == 1
    finally:
        app.dependency_overrides.clear()
        asyncio.run(mock_site_client.aclose())
        asyncio.run(mock_gemini_client.aclose())
