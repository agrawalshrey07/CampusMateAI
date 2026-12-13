from datetime import date, datetime, timezone
import asyncio
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pymupdf
import pytest

from app.api.v1.endpoints.notices import (
    get_notice_fetcher_service,
    get_notice_repository,
    get_pdf_reader_service,
)
from app.core.config import Settings
from app.db.database import DatabaseManager
from app.db.notice_repository import NoticeRepository
from app.main import app
from app.services.notice_fetcher import (
    MITS_NOTICE_FEEDS,
    NoticeFetcherService,
    filter_notices_by_date,
    parse_pub_date,
    parse_rss_feed,
)
from app.services.pdf_reader import PDFReaderService

BASE_URL = "https://web.mitsgwalior.in/"

SAMPLE_ACADEMIC_RSS = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Academic - MITS Gwalior</title>
    <link>https://web.mitsgwalior.in/academic</link>
    <item>
      <title>Payment of Academic Fees || Session Jan - June 2027</title>
      <link>https://web.mitsgwalior.in/academic/payment-of-academic-fees-session-jan-june-2027</link>
      <guid isPermaLink="true">https://web.mitsgwalior.in/academic/payment-of-academic-fees-session-jan-june-2027</guid>
      <description><![CDATA[
        <p>Academic fee payment schedule notice.</p>
        <p><a href="/images/NP/MISC/2026/Notice%20No.%20236.pdf">Click here to Download</a></p>
        <object data="/images/NP/MISC/2026/Notice%20No.%20236.pdf" type="application/pdf"></object>
      ]]></description>
      <category>Academic</category>
      <pubDate>Fri, 11 Dec 2026 15:31:53 +0530</pubDate>
    </item>
    <item>
      <title>Undated Academic Circular</title>
      <link>https://web.mitsgwalior.in/academic/undated-circular</link>
      <description><![CDATA[<p>General academic instructions without date.</p>]]></description>
      <category>Academic</category>
    </item>
  </channel>
</rss>
"""

SAMPLE_EXAM_RSS = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Exam Notices - MITS Gwalior</title>
    <item>
      <title>Revised Time Table December 2026</title>
      <link>https://web.mitsgwalior.in/exam/revised-time-table-dec-2026</link>
      <description><![CDATA[<p>Updated exam timetable.</p><a href="https://web.mitsgwalior.in/images/Exam/tt.pdf">PDF</a>]]></description>
      <category>Examination</category>
      <pubDate>Sun, 13 Dec 2026 16:50:21 +0530</pubDate>
    </item>
    <item>
      <title>Old Exam Notification</title>
      <link>https://web.mitsgwalior.in/exam/old-exam-notification</link>
      <description><![CDATA[<p>Archived exam notice.</p>]]></description>
      <category>Examination</category>
      <pubDate>Mon, 02 Nov 2026 10:00:00 +0530</pubDate>
    </item>
  </channel>
</rss>
"""

SAMPLE_SCHOLARSHIP_RSS_WITH_DUP = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Scholarship - MITS Gwalior</title>
    <item>
      <title>Payment of Academic Fees || Session Jan - June 2027</title>
      <link>https://web.mitsgwalior.in/all-scholarship/payment-of-academic-fees-session-jan-june-2027</link>
      <description><![CDATA[<a href="/images/NP/MISC/2026/Notice%20No.%20236.pdf">Download</a>]]></description>
      <category>Scholarship</category>
      <pubDate>Fri, 11 Dec 2026 15:31:53 +0530</pubDate>
    </item>
    <item>
      <title>AICTE Pragati Scholarship Notice</title>
      <link>https://web.mitsgwalior.in/all-scholarship/aicte-pragati</link>
      <description><![CDATA[<p>Apply on NSP portal.</p>]]></description>
      <category>Scholarship</category>
      <pubDate>Thu, 26 Nov 2026 16:49:28 +0530</pubDate>
    </item>
  </channel>
</rss>
"""

EMPTY_RSS = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Empty</title></channel></rss>
"""


def test_parse_pub_date_converts_to_utc_and_never_invents_dates() -> None:
    dt = parse_pub_date("Sun, 13 Dec 2026 16:50:21 +0530")
    assert dt is not None
    assert dt.tzinfo == timezone.utc
    assert dt == datetime(2026, 12, 13, 11, 20, 21, tzinfo=timezone.utc)

    assert parse_pub_date(None) is None
    assert parse_pub_date("") is None
    assert parse_pub_date("not-a-real-date") is None


def test_parse_rss_feed_extracts_fields_and_deduplicates_pdfs() -> None:
    notices = parse_rss_feed(SAMPLE_ACADEMIC_RSS, default_category="Academic", base_url=BASE_URL)
    assert len(notices) == 2

    fee_notice = notices[0]
    assert fee_notice.title == "Payment of Academic Fees || Session Jan - June 2027"
    assert fee_notice.link == "https://web.mitsgwalior.in/academic/payment-of-academic-fees-session-jan-june-2027"
    assert fee_notice.category == "Academic"
    assert fee_notice.published_date == datetime(2026, 12, 11, 10, 1, 53, tzinfo=timezone.utc)
    assert fee_notice.has_pdf is True
    assert fee_notice.pdf_urls == ["https://web.mitsgwalior.in/images/NP/MISC/2026/Notice%20No.%20236.pdf"]
    assert fee_notice.description == "Academic fee payment schedule notice. Click here to Download"

    undated = notices[1]
    assert undated.published_date is None
    assert undated.has_pdf is False


def test_parse_rss_feed_rejects_invalid_and_unsafe_xml() -> None:
    with pytest.raises(ValueError):
        parse_rss_feed("<html><body>Not RSS</body>", default_category="Academic", base_url=BASE_URL)

    unsafe_xml = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><rss><channel/></rss>'
    with pytest.raises(ValueError):
        parse_rss_feed(unsafe_xml, default_category="Academic", base_url=BASE_URL)


def test_parse_rss_feed_allows_html_doctype_inside_cdata() -> None:
    rss_with_cdata_html = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Academic - MITS Gwalior</title>
    <item>
      <title>Fee Notice With Embedded HTML</title>
      <link>https://web.mitsgwalior.in/academic/fee-notice</link>
      <description><![CDATA[<!DOCTYPE html><html><body><p>Pay fees on time.</p></body></html>]]></description>
      <category>Academic</category>
      <pubDate>Fri, 11 Dec 2026 15:31:53 +0530</pubDate>
    </item>
  </channel>
</rss>"""
    notices = parse_rss_feed(rss_with_cdata_html, default_category="Academic", base_url=BASE_URL)
    assert len(notices) == 1
    assert notices[0].description == "Pay fees on time."


def test_filter_notices_by_date_handles_bounds_and_missing_dates() -> None:
    academic = parse_rss_feed(SAMPLE_ACADEMIC_RSS, default_category="Academic", base_url=BASE_URL)
    exam = parse_rss_feed(SAMPLE_EXAM_RSS, default_category="Examination", base_url=BASE_URL)
    all_items = academic + exam

    assert len(filter_notices_by_date(all_items)) == 4

    dec_only = filter_notices_by_date(
        all_items,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 31),
    )
    assert {n.title for n in dec_only} == {
        "Payment of Academic Fees || Session Jan - June 2027",
        "Revised Time Table December 2026",
    }

    exact_day = filter_notices_by_date(
        all_items,
        start_date=date(2026, 12, 11),
        end_date=date(2026, 12, 11),
    )
    assert [n.title for n in exact_day] == ["Payment of Academic Fees || Session Jan - June 2027"]


def test_fetcher_fetches_all_8_categories_deduplicates_and_handles_errors() -> None:
    requested_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path_with_query = f"{request.url.path}?{request.url.query.decode()}"
        requested_paths.append(path_with_query)

        if request.url.path == "/academic":
            return httpx.Response(200, text=SAMPLE_ACADEMIC_RSS)
        if request.url.path == "/exam":
            return httpx.Response(200, text=SAMPLE_EXAM_RSS)
        if request.url.path == "/all-scholarship":
            return httpx.Response(200, text=SAMPLE_SCHOLARSHIP_RSS_WITH_DUP)
        if request.url.path == "/all-tenders":
            return httpx.Response(503, text="Service Unavailable")
        if request.url.path == "/recruitment":
            return httpx.Response(200, text="<broken><xml>")
        if request.url.path == "/notifications":
            raise httpx.ReadTimeout("Timed out", request=request)
        return httpx.Response(200, text=EMPTY_RSS)

    async def run_fetch():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service = NoticeFetcherService(
                Settings(college_notice_base_url=BASE_URL),
                client=client,
            )
            return await service.fetch_notices()

    notices = asyncio.run(run_fetch())

    expected_paths = {feed.path for feed in MITS_NOTICE_FEEDS}
    assert set(requested_paths) == expected_paths

    # Cross-posted "Payment of Academic Fees" in /all-scholarship should be deduplicated.
    titles = [n.title for n in notices]
    assert titles.count("Payment of Academic Fees || Session Jan - June 2027") == 1
    assert titles == [
        "Revised Time Table December 2026",
        "Payment of Academic Fees || Session Jan - June 2027",
        "AICTE Pragati Scholarship Notice",
        "Old Exam Notification",
        "Undated Academic Circular",
    ]


def _make_sample_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


def test_notices_api_endpoint_returns_filtered_notices(tmp_path: Path) -> None:
    sample_pdf = _make_sample_pdf("Mocked PDF attachment content")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(".pdf"):
            return httpx.Response(200, content=sample_pdf, headers={"content-type": "application/pdf"})
        if request.url.path == "/academic":
            return httpx.Response(200, text=SAMPLE_ACADEMIC_RSS)
        if request.url.path == "/exam":
            return httpx.Response(200, text=SAMPLE_EXAM_RSS)
        return httpx.Response(200, text=EMPTY_RSS)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    test_settings = Settings(college_notice_base_url=BASE_URL)
    override_fetcher = NoticeFetcherService(test_settings, client=mock_client)
    override_pdf_reader = PDFReaderService(
        settings=test_settings,
        cache_dir=tmp_path / "pdf_cache",
        client=mock_client,
    )
    override_repo = NoticeRepository(DatabaseManager(tmp_path / "test_notices.db"))

    app.dependency_overrides[get_notice_fetcher_service] = lambda: override_fetcher
    app.dependency_overrides[get_pdf_reader_service] = lambda: override_pdf_reader
    app.dependency_overrides[get_notice_repository] = lambda: override_repo
    try:
        client = TestClient(app)

        resp = client.get("/api/v1/notices?start_date=2026-12-01&end_date=2026-12-13")
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["status"] == "ok"
        assert payload["total"] == 2
        assert [item["title"] for item in payload["items"]] == [
            "Revised Time Table December 2026",
            "Payment of Academic Fees || Session Jan - June 2027",
        ]

        cat_resp = client.get("/api/v1/notices?category=Examination")
        assert cat_resp.status_code == 200
        assert cat_resp.json()["total"] == 2

        bad_range = client.get("/api/v1/notices?start_date=2026-12-15&end_date=2026-12-01")
        assert bad_range.status_code == 400
    finally:
        app.dependency_overrides.clear()
        asyncio.run(mock_client.aclose())
