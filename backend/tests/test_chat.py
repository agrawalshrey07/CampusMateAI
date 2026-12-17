import asyncio
from datetime import date, datetime, timezone
import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pymupdf
import pytest

from app.api.v1.endpoints.chat import get_gemini_service
from app.api.v1.endpoints.notices import (
    get_deadline_extractor_service,
    get_notice_fetcher_service,
    get_notice_repository,
    get_pdf_reader_service,
)
from app.services.deadline_extractor import DeadlineExtractorService
from app.core.config import Settings
from app.db.database import DatabaseManager
from app.db.notice_repository import NoticeRepository
from app.main import app
from app.models.chat import ChatRequest
from app.models.notice import NoticeRecord
from app.services.chat_context import build_chat_context, extract_query_keywords
from app.services.chat_service import ChatService
from app.services.gemini_service import GeminiService, GeminiServiceError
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


def test_extract_query_keywords_and_relevance_ranking() -> None:
    keywords = extract_query_keywords("When is the last date for B.Tech. 2nd semester fee payment at MITS Gwalior?")
    assert "btech" in keywords
    assert "semester" in keywords
    assert "fee" in keywords
    assert "payment" in keywords
    assert "mits" not in keywords
    assert "gwalior" not in keywords

    long_pdf_prefix = "General header text. " * 220
    fee_notice = NoticeRecord(
        id="n-fee",
        title="Payment of Academic Fees || Session Jan - June 2027",
        published_date=datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc),
        category="Academic",
        link="https://web.mitsgwalior.in/academic/fees-2027",
        source_url="https://web.mitsgwalior.in/academic/fees-2027",
        pdf_urls=["https://web.mitsgwalior.in/images/fee-236.pdf"],
        has_pdf=True,
        extracted_pdf_text=f"{long_pdf_prefix} Last date for II semester B.Tech. fee payment is 20 December 2026.",
        pdf_extraction_status="extracted",
    )
    exam_notice = NoticeRecord(
        id="n-exam",
        title="Ph.D. Coursework Major Timetable",
        published_date=datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc),
        category="Examination",
        link="https://web.mitsgwalior.in/exam/phd-tt",
        source_url="https://web.mitsgwalior.in/exam/phd-tt",
        description="Timetable for Ph.D. coursework exam.",
    )

    bundle = build_chat_context(
        records=[exam_notice, fee_notice],
        query="What is the last date for B.Tech. fee payment?",
        max_chars_per_notice=400,
    )

    assert bundle.used_fallback is False
    assert bundle.selected_records[0].id == "n-fee"
    assert "20 December 2026" in bundle.context_text
    assert len(bundle.citations) == 1
    assert bundle.citations[0].title == "Payment of Academic Fees || Session Jan - June 2027"
    assert bundle.citations[0].department == "Academic"
    assert bundle.citations[0].has_pdf is True
    assert "2026-12-11" in bundle.sources[0]
    assert "https://web.mitsgwalior.in/academic/fees-2027" in bundle.sources[0]


def test_gemini_service_calls_api_and_extracts_answer() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key_header"] = request.headers.get("x-goog-api-key")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "The fee payment deadline is 20 December 2026."}]
                        }
                    }
                ]
            },
        )

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            settings = Settings(gemini_api_key="test-secret-key", gemini_model="gemini-3.5-flash-lite")
            svc = GeminiService(settings=settings, client=client)
            return await svc.summarize_and_answer(
                query="When is fee payment due?",
                context="[Notice 1]\nTitle: Fee Notice\nExtracted PDF Text: Deadline 20 December 2026.",
            )

    answer = asyncio.run(run_test())

    assert answer == "The fee payment deadline is 20 December 2026."
    assert captured["url"] == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    assert captured["api_key_header"] == "test-secret-key"
    assert "Official MITS Gwalior Notices Context:" in captured["body"]["contents"][0]["parts"][0]["text"]
    assert "systemInstruction" in captured["body"]


def test_gemini_service_error_handling() -> None:
    async def run_unconfigured():
        svc = GeminiService(Settings(gemini_api_key=""))
        with pytest.raises(GeminiServiceError) as exc_info:
            await svc.summarize_and_answer("Hello", "Context")
        return exc_info.value

    assert asyncio.run(run_unconfigured()).reason == "unconfigured"

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    async def run_timeout():
        async with httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler)) as client:
            svc = GeminiService(Settings(gemini_api_key="real-key"), client=client)
            with pytest.raises(GeminiServiceError) as exc_info:
                await svc.summarize_and_answer("Hello", "Context")
            return exc_info.value

    assert asyncio.run(run_timeout()).reason == "timeout"

    def error_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "Rate limit exceeded"}})

    async def run_api_error():
        async with httpx.AsyncClient(transport=httpx.MockTransport(error_handler)) as client:
            svc = GeminiService(Settings(gemini_api_key="real-key"), client=client)
            with pytest.raises(GeminiServiceError) as exc_info:
                await svc.summarize_and_answer("Hello", "Context")
            return exc_info.value

    err = asyncio.run(run_api_error())
    assert err.reason == "api_error"
    assert "Rate limit exceeded" in err.message


def test_chat_api_end_to_end_with_sync_pdf_and_citations(tmp_path: Path) -> None:
    fee_pdf = _make_pdf_bytes("Notice No. 236: II Semester Academic Fee last date is 20 December 2026 without late fee.")
    gemini_calls: list[dict] = []

    def site_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/images/fee-236.pdf":
            return httpx.Response(200, content=fee_pdf, headers={"content-type": "application/pdf"})
        if request.url.path == "/academic":
            return httpx.Response(
                200,
                text=_build_rss(
                    """
                    <item>
                      <title>Payment of Academic Fees || Session Jan - June 2027</title>
                      <link>https://web.mitsgwalior.in/academic/fee-jan-june-2027</link>
                      <description><![CDATA[<a href="/images/fee-236.pdf">Download Notice 236</a>]]></description>
                      <category>Academic</category>
                      <pubDate>Fri, 11 Dec 2026 15:31:53 +0530</pubDate>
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
                      <title>Revised Time Table December 2026</title>
                      <link>https://web.mitsgwalior.in/exam/tt-dec-2026</link>
                      <description><![CDATA[<p>Exam schedule updated.</p>]]></description>
                      <category>Examination</category>
                      <pubDate>Sun, 13 Dec 2026 16:50:21 +0530</pubDate>
                    </item>
                    """,
                    "Examination",
                ),
            )
        return httpx.Response(200, text=EMPTY_RSS)

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        gemini_calls.append(body)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": (
                                        "According to 'Payment of Academic Fees || Session Jan - June 2027' "
                                        "(published 2026-12-11), the last date for II Semester fee payment "
                                        "without late fee is 20 December 2026."
                                    )
                                }
                            ]
                        }
                    }
                ]
            },
        )

    site_client = httpx.AsyncClient(transport=httpx.MockTransport(site_handler))
    gemini_client = httpx.AsyncClient(transport=httpx.MockTransport(gemini_handler))
    settings = Settings(
        college_notice_base_url=BASE_URL,
        gemini_api_key="valid-test-key",
        gemini_model="gemini-3.5-flash-lite",
    )
    repo = NoticeRepository(DatabaseManager(tmp_path / "chat_e2e.db"))

    app.dependency_overrides[get_notice_fetcher_service] = lambda: NoticeFetcherService(settings, client=site_client)
    app.dependency_overrides[get_pdf_reader_service] = lambda: PDFReaderService(
        settings=settings,
        cache_dir=tmp_path / "pdf_cache",
        client=site_client,
    )
    app.dependency_overrides[get_notice_repository] = lambda: repo
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(settings=settings, client=gemini_client)
    app.dependency_overrides[get_deadline_extractor_service] = lambda: DeadlineExtractorService(gemini_service=None)

    try:
        client = TestClient(app)

        resp = client.post(
            "/api/v1/chat",
            json={
                "query": "What is the last date for II semester academic fee payment?",
                "start_date": "2026-12-01",
                "end_date": "2026-12-14",
                "category": "Academic",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["gemini_configured"] is True
        assert "20 December 2026" in data["answer"]
        assert data["matched_notices"] == 1
        assert len(data["sources"]) == 1
        assert "Payment of Academic Fees || Session Jan - June 2027" in data["sources"][0]
        assert "https://web.mitsgwalior.in/academic/fee-jan-june-2027" in data["sources"][0]
        assert len(data["citations"]) == 1
        assert data["citations"][0]["pdf_urls"] == ["https://web.mitsgwalior.in/images/fee-236.pdf"]
        assert data["citations"][0]["department"] == "Academic"
        assert data["citations"][0]["has_pdf"] is True

        # Verify Gemini prompt included extracted PDF text
        assert len(gemini_calls) == 1
        prompt_text = gemini_calls[0]["contents"][0]["parts"][0]["text"]
        assert "20 December 2026 without late fee" in prompt_text

        # Empty date filter should return no_notices without calling Gemini
        empty_resp = client.post(
            "/api/v1/chat",
            json={
                "query": "Any notices?",
                "start_date": "2025-01-01",
                "end_date": "2025-01-31",
            },
        )
        assert empty_resp.status_code == 200
        empty_data = empty_resp.json()
        assert empty_data["status"] == "no_notices"
        assert empty_data["sources"] == []
        assert len(gemini_calls) == 1  # No extra Gemini call

        # Invalid date range should return 400
        bad_resp = client.post(
            "/api/v1/chat",
            json={
                "query": "Any notices?",
                "start_date": "2026-12-20",
                "end_date": "2026-12-01",
            },
        )
        assert bad_resp.status_code == 400
    finally:
        app.dependency_overrides.clear()
        asyncio.run(site_client.aclose())
        asyncio.run(gemini_client.aclose())


def test_chat_service_handles_unconfigured_key_gemini_failure_and_sync_fallback(tmp_path: Path) -> None:
    repo = NoticeRepository(DatabaseManager(tmp_path / "fallback.db"))
    repo.insert_notice(
        NoticeRecord(
            id="n-1",
            title="Scholarship Notice 2026",
            published_date=datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
            category="Scholarship",
            link="https://web.mitsgwalior.in/all-scholarship/s1",
            source_url="https://web.mitsgwalior.in/all-scholarship/s1",
            extracted_pdf_text="Apply for Post Matric Scholarship before 30 Dec 2026.",
            pdf_extraction_status="extracted",
        )
    )

    class FailingSyncService(NoticeSyncService):
        async def sync_notices(self, verify_pdf_changes: bool = False, now=None):  # type: ignore[override]
            raise RuntimeError("RSS network down")

    settings = Settings(college_notice_base_url=BASE_URL, gemini_api_key="")
    failing_sync = FailingSyncService(
        fetcher=NoticeFetcherService(settings),
        pdf_reader=PDFReaderService(settings=settings, cache_dir=tmp_path / "cache"),
        repository=repo,
    )

    async def run_unconfigured():
        chat_svc = ChatService(
            sync_service=failing_sync,
            repository=repo,
            gemini_service=GeminiService(settings=settings),
        )
        return await chat_svc.answer_query(ChatRequest(query="Scholarship deadline?"))

    unconfigured_resp = asyncio.run(run_unconfigured())
    assert unconfigured_resp.status == "unconfigured"
    assert unconfigured_resp.gemini_configured is False
    assert unconfigured_resp.matched_notices == 1
    assert "Scholarship Notice 2026" in unconfigured_resp.sources[0]

    # Now test configured key + Gemini 500 error while RSS sync fails: still falls back cleanly
    def failing_gemini(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"message": "Internal model error"}})

    async def run_gemini_error():
        async with httpx.AsyncClient(transport=httpx.MockTransport(failing_gemini)) as client:
            cfg = Settings(college_notice_base_url=BASE_URL, gemini_api_key="real-key")
            chat_svc = ChatService(
                sync_service=failing_sync,
                repository=repo,
                gemini_service=GeminiService(settings=cfg, client=client),
            )
            return await chat_svc.answer_query(ChatRequest(query="Scholarship deadline?"))

    err_resp = asyncio.run(run_gemini_error())
    assert err_resp.status == "error"
    assert err_resp.gemini_configured is True
    assert "Internal model error" in err_resp.answer
    assert "real-key" not in err_resp.answer
    assert len(err_resp.sources) == 1
