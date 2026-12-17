import asyncio
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import httpx
import pymupdf
import pytest

from app.api.v1.deps import get_gemini_service
from app.api.v1.endpoints.notices import (
    get_notice_fetcher_service,
    get_notice_repository,
    get_pdf_reader_service,
)
from app.services.gemini_service import GeminiService
from app.core.config import Settings
from app.db.database import DatabaseManager
from app.db.notice_repository import NoticeRepository
from app.main import app
from app.models.notice import NoticeRecord
from app.models.pdf import PDFDocumentResult
from app.services.notice_fetcher import NoticeFetcherService
from app.services.notice_sync import NoticeSyncService
from app.services.pdf_reader import PDFReaderService

BASE_URL = "https://web.mitsgwalior.in/"
EMPTY_RSS = '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>Empty</title></channel></rss>'


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


def _build_rss(items_xml: str, category: str = "Academic") -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f"<rss version=\"2.0\"><channel><title>{category}</title>{items_xml}</channel></rss>"
    )


def test_repository_insert_update_retrieve_search_and_duplicate_prevention(tmp_path: Path) -> None:
    repo = NoticeRepository(DatabaseManager(tmp_path / "repo.db"))
    pub_dt = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)

    record = NoticeRecord(
        id="notice-001",
        title="Fee Payment Circular",
        description="Submit semester tuition fees before deadline.",
        published_date=pub_dt,
        category="Academic",
        department="Academic",
        link="https://web.mitsgwalior.in/academic/fee-payment",
        source_url="https://web.mitsgwalior.in/academic/fee-payment",
        pdf_urls=["https://web.mitsgwalior.in/images/fee.pdf"],
        has_pdf=True,
        extracted_pdf_text="Late fee penalty Rs 500 after December 20.",
        pdf_extraction_status="extracted",
        pdfs=[
            PDFDocumentResult(
                url="https://web.mitsgwalior.in/images/fee.pdf",
                status="extracted",
                text="Late fee penalty Rs 500 after December 20.",
                page_count=1,
                content_sha256="hash-v1",
            )
        ],
        content_hash="ch-1",
    )

    inserted = repo.insert_notice(record)
    assert inserted.id == "notice-001"
    assert repo.count_notices() == 1

    # Duplicate ID or duplicate link must be rejected by SQLite constraints.
    with pytest.raises(sqlite3.IntegrityError):
        repo.insert_notice(record)
    with pytest.raises(sqlite3.IntegrityError):
        repo.insert_notice(record.model_copy(update={"id": "notice-002"}))

    # Retrieval by ID and link
    fetched_by_id = repo.get_notice_by_id("notice-001")
    assert fetched_by_id is not None
    assert fetched_by_id.extracted_pdf_text == "Late fee penalty Rs 500 after December 20."
    assert len(fetched_by_id.pdfs) == 1
    assert repo.get_notice_by_link("https://web.mitsgwalior.in/academic/fee-payment") is not None

    # Update existing record
    updated = repo.update_notice(
        fetched_by_id.model_copy(
            update={
                "title": "Updated Fee Payment Circular",
                "extracted_pdf_text": "Extended deadline December 25.",
            }
        )
    )
    assert updated.title == "Updated Fee Payment Circular"
    assert repo.count_notices() == 1

    # Search matches across title, description, and extracted PDF text
    assert len(repo.search_notices("December 25")) == 1
    assert len(repo.search_notices("tuition")) == 1
    assert len(repo.search_notices("Updated Fee")) == 1
    assert len(repo.search_notices("nonexistent-keyword")) == 0

    # Date and category filtering
    assert len(repo.list_notices(start_date=date(2026, 12, 11), end_date=date(2026, 12, 11))) == 1
    assert len(repo.list_notices(start_date=date(2026, 12, 12))) == 0
    assert len(repo.list_notices(category="academic")) == 1
    assert len(repo.list_notices(category="Examination")) == 0


def test_sync_inserts_new_skips_unchanged_and_updates_changed_notices_and_pdfs(tmp_path: Path) -> None:
    pdf_v1 = _make_pdf_bytes("Original Exam Schedule Version 1")
    pdf_v2 = _make_pdf_bytes("Revised Exam Schedule Version 2 Room 304")
    extra_pdf = _make_pdf_bytes("Seating Plan Addendum")

    state = {
        "phase": 1,
        "pdf_get_calls": 0,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/images/exam-tt.pdf":
            state["pdf_get_calls"] += 1
            if state["phase"] in {1, 2}:
                return httpx.Response(
                    200,
                    content=pdf_v1,
                    headers={"content-type": "application/pdf", "etag": '"v1"'},
                )
            # Phase 3 & 4: PDF bytes at the same URL changed
            if request.headers.get("if-none-match") == '"v2"' and state["phase"] == 4:
                return httpx.Response(304, headers={"etag": '"v2"'})
            return httpx.Response(
                200,
                content=pdf_v2,
                headers={"content-type": "application/pdf", "etag": '"v2"'},
            )

        if path == "/images/seating.pdf":
            state["pdf_get_calls"] += 1
            return httpx.Response(200, content=extra_pdf, headers={"content-type": "application/pdf"})

        if path == "/academic":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Academic Calendar 2026-27</title>
                      <link>https://web.mitsgwalior.in/academic/calendar</link>
                      <description><![CDATA[<p>Official calendar.</p>]]></description>
                      <category>Academic</category>
                      <pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """,
                    "Academic",
                ),
            )

        if path == "/exam":
            if state["phase"] in {1, 2}:
                return httpx.Response(
                    200,
                    text=_build_rss(
                        """
                        <item>
                          <title>Exam Time Table Dec 2026</title>
                          <link>https://web.mitsgwalior.in/exam/tt-dec-2026</link>
                          <description><![CDATA[<a href="/images/exam-tt.pdf">Download</a>]]></description>
                          <category>Examination</category>
                          <pubDate>Sun, 13 Dec 2026 16:50:21 +0530</pubDate>
                        </item>
                        """,
                        "Examination",
                    ),
                )
            # Phase 3+: Notice title/description updated and a second PDF added, plus exam-tt.pdf content changed
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Exam Time Table Dec 2026 (Revised)</title>
                      <link>https://web.mitsgwalior.in/exam/tt-dec-2026</link>
                      <description><![CDATA[
                        <p>Updated schedule and seating plan.</p>
                        <a href="/images/exam-tt.pdf">Timetable</a>
                        <a href="/images/seating.pdf">Seating</a>
                      ]]></description>
                      <category>Examination</category>
                      <pubDate>Sun, 13 Dec 2026 16:50:21 +0530</pubDate>
                    </item>
                    """,
                    "Examination",
                ),
            )

        # Phase 2+: Cross-posted duplicate of the same Academic notice under /notifications
        if path == "/notifications" and state["phase"] >= 2:
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Academic Calendar 2026-27</title>
                      <link>https://web.mitsgwalior.in/notifications/calendar-copy</link>
                      <description><![CDATA[<p>Official calendar.</p>]]></description>
                      <category>Notifications</category>
                      <pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """,
                    "Notifications",
                ),
            )

        return httpx.Response(200, text=EMPTY_RSS)

    async def run_sync_scenarios():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            settings = Settings(college_notice_base_url=BASE_URL)
            fetcher = NoticeFetcherService(settings, client=client)
            pdf_reader = PDFReaderService(
                settings=settings,
                cache_dir=tmp_path / "pdf_cache",
                client=client,
            )
            repo = NoticeRepository(DatabaseManager(tmp_path / "sync.db"))
            sync_service = NoticeSyncService(fetcher=fetcher, pdf_reader=pdf_reader, repository=repo)

            # 1. Initial sync: inserts 2 notices and extracts 1 PDF
            res1 = await sync_service.sync_notices()
            calls_after_1 = state["pdf_get_calls"]

            # 2. Second sync (unchanged notices + cross-posted duplicate in /notifications):
            # Must NOT re-download PDFs and must NOT insert duplicates.
            state["phase"] = 2
            res2 = await sync_service.sync_notices()
            calls_after_2 = state["pdf_get_calls"]

            # 3. Third sync: exam notice updated + exam-tt.pdf bytes changed + seating.pdf added
            state["phase"] = 3
            res3 = await sync_service.sync_notices()
            updated_exam = repo.get_notice_by_link("https://web.mitsgwalior.in/exam/tt-dec-2026")

            # 4. Fourth sync with verify_pdf_changes=True receiving 304 Not Modified
            state["phase"] = 4
            res4 = await sync_service.sync_notices(verify_pdf_changes=True)

            total_rows = repo.count_notices()
            return res1, calls_after_1, res2, calls_after_2, res3, updated_exam, res4, total_rows

    res1, calls_1, res2, calls_2, res3, updated_exam, res4, total_rows = asyncio.run(run_sync_scenarios())

    # Phase 1 assertions
    assert res1.inserted == 2
    assert res1.updated == 0
    assert calls_1 == 1

    # Phase 2 assertions: unchanged notices & cross-posted duplicate prevented, 0 extra PDF downloads
    assert res2.inserted == 0
    assert res2.updated == 0
    assert res2.unchanged == 2
    assert calls_2 == 1
    assert total_rows == 2

    # Phase 3 assertions: updated notice re-extracts changed PDF + new PDF and preserves original pubDate
    assert res3.inserted == 0
    assert res3.updated == 1
    assert res3.unchanged == 1
    assert updated_exam is not None
    assert updated_exam.title == "Exam Time Table Dec 2026 (Revised)"
    assert updated_exam.published_date == datetime(2026, 12, 13, 11, 20, 21, tzinfo=timezone.utc)
    assert updated_exam.pdf_extraction_status == "extracted"
    assert updated_exam.extracted_pdf_text is not None
    assert "Version 2 Room 304" in updated_exam.extracted_pdf_text
    assert "Seating Plan Addendum" in updated_exam.extracted_pdf_text
    assert "Version 1" not in updated_exam.extracted_pdf_text

    # Phase 4 assertions: 304 Not Modified keeps stored record unchanged
    assert res4.unchanged == 2
    assert res4.updated == 0


def test_sync_detects_silent_pdf_replacement_with_verify_pdf_changes(tmp_path: Path) -> None:
    pdf_v1 = _make_pdf_bytes("Initial PDF Body")
    pdf_v2 = _make_pdf_bytes("Silently Replaced PDF Body")
    phase = {"step": 1}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/images/circular.pdf":
            body = pdf_v1 if phase["step"] == 1 else pdf_v2
            etag = '"1"' if phase["step"] == 1 else '"2"'
            return httpx.Response(200, content=body, headers={"content-type": "application/pdf", "etag": etag})
        if request.url.path == "/academic":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Static RSS Title</title>
                      <link>https://web.mitsgwalior.in/academic/static</link>
                      <description><![CDATA[<a href="/images/circular.pdf">PDF</a>]]></description>
                      <category>Academic</category>
                      <pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """
                ),
            )
        return httpx.Response(200, text=EMPTY_RSS)

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            settings = Settings(college_notice_base_url=BASE_URL)
            sync_service = NoticeSyncService(
                fetcher=NoticeFetcherService(settings, client=client),
                pdf_reader=PDFReaderService(settings=settings, cache_dir=tmp_path / "cache", client=client),
                repository=NoticeRepository(DatabaseManager(tmp_path / "silent.db")),
            )
            await sync_service.sync_notices()
            phase["step"] = 2
            res = await sync_service.sync_notices(verify_pdf_changes=True)
            stored = sync_service.repository.get_notice_by_link("https://web.mitsgwalior.in/academic/static")
            return res, stored

    res, stored = asyncio.run(run_test())
    assert res.updated == 1
    assert stored is not None
    assert stored.extracted_pdf_text == "Silently Replaced PDF Body"


def test_notices_api_search_and_detail_endpoints(tmp_path: Path) -> None:
    pdf_bytes = _make_pdf_bytes("Hostel allotment deadline 18 December 2026")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/images/hostel.pdf":
            return httpx.Response(200, content=pdf_bytes, headers={"content-type": "application/pdf"})
        if request.url.path == "/academic":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Hostel Allotment Notice</title>
                      <link>https://web.mitsgwalior.in/academic/hostel</link>
                      <description><![CDATA[<a href="/images/hostel.pdf">View</a>]]></description>
                      <category>Academic</category>
                      <pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """
                ),
            )
        return httpx.Response(200, text=EMPTY_RSS)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = Settings(college_notice_base_url=BASE_URL)
    repo = NoticeRepository(DatabaseManager(tmp_path / "api.db"))

    app.dependency_overrides[get_notice_fetcher_service] = lambda: NoticeFetcherService(settings, client=mock_client)
    app.dependency_overrides[get_pdf_reader_service] = lambda: PDFReaderService(
        settings=settings,
        cache_dir=tmp_path / "pdf_cache",
        client=mock_client,
    )
    app.dependency_overrides[get_notice_repository] = lambda: repo
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(Settings(gemini_api_key=""))
    try:
        client = TestClient(app)

        # Search by text inside the extracted PDF
        search_resp = client.get("/api/v1/notices?search=allotment")
        assert search_resp.status_code == 200
        search_data = search_resp.json()
        assert search_data["total"] == 1
        notice_id = search_data["items"][0]["id"]

        detail_resp = client.get(f"/api/v1/notices/{notice_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()["notice"]
        assert detail["pdf_extraction_status"] == "extracted"
        assert "18 December 2026" in detail["extracted_pdf_text"]

        missing_resp = client.get("/api/v1/notices/does-not-exist")
        assert missing_resp.status_code == 404
    finally:
        app.dependency_overrides.clear()
        asyncio.run(mock_client.aclose())


def test_24h_pdf_revalidation_unchanged_304_changed_and_failure_preservation(tmp_path: Path) -> None:
    pdf_v1 = _make_pdf_bytes("Initial Syllabus PDF Text")
    pdf_v2 = _make_pdf_bytes("Silently Updated Syllabus 2027 Text")
    last_mod_v1 = "Fri, 11 Dec 2026 10:00:00 GMT"

    state = {
        "mode": "v1",  # v1 -> 304 -> fail -> v2
        "pdf_requests": 0,
        "seen_if_none_match": [],
        "seen_if_modified_since": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/images/syllabus.pdf":
            state["pdf_requests"] += 1
            if "if-none-match" in request.headers:
                state["seen_if_none_match"].append(request.headers["if-none-match"])
            if "if-modified-since" in request.headers:
                state["seen_if_modified_since"].append(request.headers["if-modified-since"])

            if state["mode"] == "v1":
                return httpx.Response(
                    200,
                    content=pdf_v1,
                    headers={
                        "content-type": "application/pdf",
                        "etag": '"syl-v1"',
                        "last-modified": last_mod_v1,
                    },
                )
            if state["mode"] == "304":
                if request.headers.get("if-none-match") == '"syl-v1"':
                    return httpx.Response(
                        304,
                        headers={"etag": '"syl-v1"', "last-modified": last_mod_v1},
                    )
                return httpx.Response(500)
            if state["mode"] == "fail":
                return httpx.Response(503, text="Upstream busy")
            if state["mode"] == "v2":
                return httpx.Response(
                    200,
                    content=pdf_v2,
                    headers={
                        "content-type": "application/pdf",
                        "etag": '"syl-v2"',
                        "last-modified": "Sun, 13 Dec 2026 12:00:00 GMT",
                    },
                )
        if request.url.path == "/academic":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Syllabus Circular</title>
                      <link>https://web.mitsgwalior.in/academic/syllabus</link>
                      <description><![CDATA[<a href="/images/syllabus.pdf">Download</a>]]></description>
                      <category>Academic</category>
                      <pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """
                ),
            )
        return httpx.Response(200, text=EMPTY_RSS)

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            settings = Settings(college_notice_base_url=BASE_URL)
            sync_service = NoticeSyncService(
                fetcher=NoticeFetcherService(settings, client=client),
                pdf_reader=PDFReaderService(settings=settings, cache_dir=tmp_path / "cache", client=client),
                repository=NoticeRepository(DatabaseManager(tmp_path / "reval.db")),
                revalidation_interval=timedelta(hours=24),
            )

            t0 = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
            res_initial = await sync_service.sync_notices(now=t0)
            reqs_after_initial = state["pdf_requests"]
            first_record = sync_service.repository.get_notice_by_link("https://web.mitsgwalior.in/academic/syllabus")

            # Before 24h (23h later): must NOT make any HTTP call for the PDF
            res_before_24h = await sync_service.sync_notices(now=t0 + timedelta(hours=23))
            reqs_after_23h = state["pdf_requests"]

            # After 24h (24h 5m later) with 304 Not Modified: conditional check runs once, no re-extraction
            state["mode"] = "304"
            res_304 = await sync_service.sync_notices(now=t0 + timedelta(hours=24, minutes=5))
            reqs_after_304 = state["pdf_requests"]
            record_after_304 = sync_service.repository.get_notice_by_link("https://web.mitsgwalior.in/academic/syllabus")

            # Within 24h of the 304 check (+6h): skipped again without HTTP call
            res_within_new_window = await sync_service.sync_notices(now=t0 + timedelta(hours=30))
            reqs_after_30h = state["pdf_requests"]

            # Next 24h window (+49h) hits temporary 503 failure: must preserve existing extracted text
            state["mode"] = "fail"
            res_fail = await sync_service.sync_notices(now=t0 + timedelta(hours=49))
            record_after_fail = sync_service.repository.get_notice_by_link("https://web.mitsgwalior.in/academic/syllabus")

            # Recovery on subsequent sync (+49h 1m) with changed PDF v2: updates hash & re-extracts text
            state["mode"] = "v2"
            res_v2 = await sync_service.sync_notices(now=t0 + timedelta(hours=49, minutes=1))
            record_after_v2 = sync_service.repository.get_notice_by_link("https://web.mitsgwalior.in/academic/syllabus")

            return (
                res_initial,
                reqs_after_initial,
                first_record,
                res_before_24h,
                reqs_after_23h,
                res_304,
                reqs_after_304,
                record_after_304,
                res_within_new_window,
                reqs_after_30h,
                res_fail,
                record_after_fail,
                res_v2,
                record_after_v2,
            )

    (
        res_initial,
        reqs_initial,
        first_record,
        res_before_24h,
        reqs_23h,
        res_304,
        reqs_304,
        record_after_304,
        res_within_new_window,
        reqs_30h,
        res_fail,
        record_after_fail,
        res_v2,
        record_after_v2,
    ) = asyncio.run(run_test())

    assert res_initial.inserted == 1
    assert reqs_initial == 1
    assert first_record is not None
    sha_v1 = first_record.pdfs[0].content_sha256
    assert sha_v1 is not None

    assert res_before_24h.unchanged == 1
    assert reqs_23h == 1  # Zero PDF HTTP calls before 24h elapsed

    assert res_304.unchanged == 1
    assert res_304.updated == 0
    assert res_304.pdfs_revalidated_not_modified == 1
    assert reqs_304 == 2
    assert state["seen_if_none_match"] == ['"syl-v1"', '"syl-v1"', '"syl-v1"']
    assert state["seen_if_modified_since"] == [last_mod_v1, last_mod_v1, last_mod_v1]
    assert record_after_304 is not None
    assert record_after_304.extracted_pdf_text == "Initial Syllabus PDF Text"
    assert record_after_304.pdfs[0].last_checked_at == datetime(2026, 12, 12, 12, 5, tzinfo=timezone.utc)

    assert res_within_new_window.unchanged == 1
    assert reqs_30h == 2  # Zero PDF HTTP calls for next 24h after 304 check

    assert res_fail.unchanged == 1
    assert record_after_fail is not None
    assert record_after_fail.extracted_pdf_text == "Initial Syllabus PDF Text"

    assert res_v2.updated == 1
    assert res_v2.pdfs_extracted == 1
    assert record_after_v2 is not None
    assert record_after_v2.extracted_pdf_text == "Silently Updated Syllabus 2027 Text"
    assert record_after_v2.pdfs[0].content_sha256 != sha_v1
    assert record_after_v2.pdfs[0].etag == '"syl-v2"'


def test_revalidation_budget_bounds_pdf_checks_per_request(tmp_path: Path) -> None:
    pdfs = {
        "/images/p1.pdf": _make_pdf_bytes("PDF One"),
        "/images/p2.pdf": _make_pdf_bytes("PDF Two"),
        "/images/p3.pdf": _make_pdf_bytes("PDF Three"),
    }
    pdf_checks = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal pdf_checks
        path = request.url.path
        if path in pdfs:
            pdf_checks += 1
            if request.headers.get("if-none-match") == f'"{path}"':
                return httpx.Response(304, headers={"etag": f'"{path}"'})
            return httpx.Response(
                200,
                content=pdfs[path],
                headers={"content-type": "application/pdf", "etag": f'"{path}"'},
            )
        if path == "/academic":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item><title>N1</title><link>https://web.mitsgwalior.in/academic/n1</link><description><![CDATA[<a href="/images/p1.pdf">1</a>]]></description><pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate></item>
                    <item><title>N2</title><link>https://web.mitsgwalior.in/academic/n2</link><description><![CDATA[<a href="/images/p2.pdf">2</a>]]></description><pubDate>Fri, 11 Dec 2026 11:00:00 +0530</pubDate></item>
                    <item><title>N3</title><link>https://web.mitsgwalior.in/academic/n3</link><description><![CDATA[<a href="/images/p3.pdf">3</a>]]></description><pubDate>Fri, 11 Dec 2026 12:00:00 +0530</pubDate></item>
                    """
                ),
            )
        return httpx.Response(200, text=EMPTY_RSS)

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            settings = Settings(college_notice_base_url=BASE_URL)
            sync_service = NoticeSyncService(
                fetcher=NoticeFetcherService(settings, client=client),
                pdf_reader=PDFReaderService(settings=settings, cache_dir=tmp_path / "cache", client=client),
                repository=NoticeRepository(DatabaseManager(tmp_path / "budget.db")),
                revalidation_interval=timedelta(hours=24),
                max_pdf_revalidations_per_sync=2,
            )

            t0 = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
            await sync_service.sync_notices(now=t0)
            after_init = pdf_checks

            # 25h later: only 2 of the 3 overdue PDFs are checked on this request; 1 is deferred
            res_batch1 = await sync_service.sync_notices(now=t0 + timedelta(hours=25))
            after_batch1 = pdf_checks

            # Next request picks up the 1 deferred PDF and defers 0
            res_batch2 = await sync_service.sync_notices(now=t0 + timedelta(hours=25, minutes=1))
            after_batch2 = pdf_checks

            # Third request within 24h does 0 PDF checks
            res_batch3 = await sync_service.sync_notices(now=t0 + timedelta(hours=25, minutes=2))
            after_batch3 = pdf_checks

            return after_init, res_batch1, after_batch1, res_batch2, after_batch2, res_batch3, after_batch3

    after_init, res_b1, after_b1, res_b2, after_b2, res_b3, after_b3 = asyncio.run(run_test())

    assert after_init == 3
    assert res_b1.pdfs_revalidated_not_modified == 2
    assert res_b1.pdfs_deferred == 1
    assert after_b1 == 5

    assert res_b2.pdfs_revalidated_not_modified == 1
    assert res_b2.pdfs_deferred == 0
    assert after_b2 == 6

    assert res_b3.pdfs_revalidated_not_modified == 0
    assert res_b3.pdfs_deferred == 0
    assert after_b3 == 6


def test_database_migration_adds_last_checked_at_to_existing_db(tmp_path: Path) -> None:
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_file)
    conn.executescript(
        """
        CREATE TABLE notices (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            published_date TEXT,
            category TEXT,
            department TEXT,
            link TEXT UNIQUE,
            source_url TEXT,
            pdf_urls_json TEXT NOT NULL DEFAULT '[]',
            has_pdf INTEGER NOT NULL DEFAULT 0,
            extracted_pdf_text TEXT,
            pdf_extraction_status TEXT NOT NULL DEFAULT 'none',
            content_hash TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_synced_at TEXT NOT NULL
        );
        CREATE TABLE notice_pdfs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            notice_id TEXT NOT NULL,
            pdf_url TEXT NOT NULL,
            position INTEGER NOT NULL DEFAULT 0,
            extraction_status TEXT NOT NULL,
            extracted_text TEXT,
            page_count INTEGER NOT NULL DEFAULT 0,
            content_sha256 TEXT,
            etag TEXT,
            last_modified TEXT,
            error TEXT,
            updated_at TEXT NOT NULL
        );
        INSERT INTO notices VALUES (
            'n1', 'Legacy Notice', NULL, NULL, 'Academic', 'Academic',
            'https://web.mitsgwalior.in/academic/n1', NULL, '["https://web.mitsgwalior.in/a.pdf"]',
            1, 'Legacy text', 'extracted', 'h1',
            '2026-12-10T00:00:00+00:00', '2026-12-10T00:00:00+00:00', '2026-12-10T00:00:00+00:00'
        );
        INSERT INTO notice_pdfs VALUES (
            1, 'n1', 'https://web.mitsgwalior.in/a.pdf', 0, 'extracted',
            'Legacy text', 1, 'sha', '"e1"', NULL, NULL, '2026-12-10T00:00:00+00:00'
        );
        """
    )
    conn.commit()
    conn.close()

    repo = NoticeRepository(DatabaseManager(db_file))
    migrated = repo.get_notice_by_id("n1")
    assert migrated is not None
    assert migrated.pdfs[0].last_checked_at == datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc)


def test_notices_category_mapping_pagination_and_sync_separation(tmp_path: Path) -> None:
    rss_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal rss_calls
        rss_calls += 1
        if request.url.path == "/academic":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Academic Calendar 2027</title>
                      <link>https://web.mitsgwalior.in/academic/cal-2027</link>
                      <description><![CDATA[<p>Even semester registration.</p>]]></description>
                      <category>Academic</category>
                      <pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """,
                    "Academic",
                ),
            )
        if request.url.path == "/exam":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>End Sem Exam Schedule</title>
                      <link>https://web.mitsgwalior.in/exam/end-sem</link>
                      <description><![CDATA[<p>Exam hall ticket notice.</p>]]></description>
                      <category>Examination</category>
                      <pubDate>Sun, 13 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """,
                    "Examination",
                ),
            )
        if request.url.path == "/all-scholarship":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Medhavi Scholarship Verification</title>
                      <link>https://web.mitsgwalior.in/all-scholarship/medhavi</link>
                      <description><![CDATA[<p>Submit documents at counter 3.</p>]]></description>
                      <category>Scholarship</category>
                      <pubDate>Sat, 12 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """,
                    "Scholarship",
                ),
            )
        if request.url.path == "/notifications":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Library Book Return Notice</title>
                      <link>https://web.mitsgwalior.in/notifications/lib-return</link>
                      <description><![CDATA[<p>Return issued books.</p>]]></description>
                      <category>Notifications</category>
                      <pubDate>Thu, 10 Dec 2026 10:00:00 +0530</pubDate>
                    </item>
                    """,
                    "Notifications",
                ),
            )
        return httpx.Response(200, text=EMPTY_RSS)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = Settings(college_notice_base_url=BASE_URL)
    repo = NoticeRepository(DatabaseManager(tmp_path / "separated.db"))

    app.dependency_overrides[get_notice_fetcher_service] = lambda: NoticeFetcherService(settings, client=mock_client)
    app.dependency_overrides[get_pdf_reader_service] = lambda: PDFReaderService(
        settings=settings,
        cache_dir=tmp_path / "pdf_cache",
        client=mock_client,
    )
    app.dependency_overrides[get_notice_repository] = lambda: repo
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(Settings(gemini_api_key=""))
    try:
        client = TestClient(app)

        # 1. Explicit sync=false on empty DB must NOT hit RSS feeds
        cold_no_sync = client.get("/api/v1/notices?sync=false")
        assert cold_no_sync.status_code == 200
        assert cold_no_sync.json()["total"] == 0
        assert rss_calls == 0

        # 2. Explicit POST /api/v1/notices/sync populates SQLite
        sync_resp = client.post("/api/v1/notices/sync")
        assert sync_resp.status_code == 200
        sync_data = sync_resp.json()
        assert sync_data["status"] == "ok"
        assert sync_data["inserted"] == 4
        calls_after_sync = rss_calls
        assert calls_after_sync > 0

        # 3. Subsequent GET /api/v1/notices reads directly from SQLite with ZERO RSS calls
        all_resp = client.get("/api/v1/notices")
        assert all_resp.status_code == 200
        assert all_resp.json()["total"] == 4
        assert rss_calls == calls_after_sync

        # 4. Frontend category mapping: Academics -> Academic, General -> Scholarship + Notifications, All -> all 4
        academics_resp = client.get("/api/v1/notices?category=Academics")
        assert academics_resp.status_code == 200
        assert academics_resp.json()["total"] == 1
        assert academics_resp.json()["items"][0]["category"] == "Academic"

        general_resp = client.get("/api/v1/notices?category=General")
        assert general_resp.status_code == 200
        assert general_resp.json()["total"] == 2
        assert {item["category"] for item in general_resp.json()["items"]} == {"Scholarship", "Notifications"}

        all_alias_resp = client.get("/api/v1/notices?category=All")
        assert all_alias_resp.status_code == 200
        assert all_alias_resp.json()["total"] == 4

        # 5. Pagination (limit + offset) preserves total count and slices items cleanly
        page1 = client.get("/api/v1/notices?limit=2&offset=0").json()
        page2 = client.get("/api/v1/notices?limit=2&offset=2").json()
        assert page1["total"] == 4
        assert page1["limit"] == 2
        assert page1["offset"] == 0
        assert len(page1["items"]) == 2
        assert page2["total"] == 4
        assert len(page2["items"]) == 2
        assert {item["id"] for item in page1["items"]}.isdisjoint(
            {item["id"] for item in page2["items"]}
        )

        # 6. Pagination also works with search, and still makes zero RSS calls
        search_page = client.get("/api/v1/notices?search=notice&limit=1&offset=0").json()
        assert search_page["total"] == 2
        assert len(search_page["items"]) == 1
        assert rss_calls == calls_after_sync
    finally:
        app.dependency_overrides.clear()
        asyncio.run(mock_client.aclose())
