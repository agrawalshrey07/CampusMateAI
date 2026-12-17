import asyncio
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pymupdf

from app.core.config import Settings
from app.models.notice import NoticeSummary
from app.services.pdf_reader import PDFReaderService, validate_pdf_url


def _make_pdf_bytes(pages: list[str]) -> bytes:
    """Create a real in-memory PDF document with the given per-page text strings."""
    doc = pymupdf.open()
    try:
        for page_text in pages:
            page = doc.new_page()
            if page_text:
                page.insert_text((72, 72), page_text)
        return doc.tobytes()
    finally:
        doc.close()


def test_validate_pdf_url() -> None:
    assert (
        validate_pdf_url("https://web.mitsgwalior.in/images/notice.pdf")
        == "https://web.mitsgwalior.in/images/notice.pdf"
    )
    assert validate_pdf_url("") is None
    assert validate_pdf_url("file:///C:/Windows/System32/calc.exe") is None
    assert validate_pdf_url("ftp://web.mitsgwalior.in/notice.pdf") is None
    assert validate_pdf_url("javascript:alert(1)") is None
    assert validate_pdf_url("https://web.mitsgwalior.in/has space.pdf") is None


def test_extract_valid_pdf_and_reuse_local_cache(tmp_path: Path) -> None:
    pdf_bytes = _make_pdf_bytes(
        [
            "MITS Gwalior Notice No. 236",
            "Last date for fee submission is 20 Dec 2026.",
        ]
    )
    download_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal download_calls
        download_calls += 1
        return httpx.Response(
            200,
            content=pdf_bytes,
            headers={"content-type": "application/pdf"},
        )

    url = "https://web.mitsgwalior.in/images/notice-236.pdf"

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service1 = PDFReaderService(
                settings=Settings(),
                cache_dir=tmp_path,
                client=client,
            )
            first = await service1.extract_pdf(url)

            # New service instance should hit the local disk cache without downloading again.
            service2 = PDFReaderService(
                settings=Settings(),
                cache_dir=tmp_path,
                client=client,
            )
            second = await service2.extract_pdf(url)
            convenience_text = await service2.extract_text_from_url(url)
            return first, second, convenience_text

    first, second, convenience_text = asyncio.run(run_test())

    assert download_calls == 1
    assert first.status == "extracted"
    assert first.cached is False
    assert first.page_count == 2
    assert first.text is not None
    assert "Notice No. 236" in first.text
    assert "20 Dec 2026" in first.text

    assert second.status == "extracted"
    assert second.cached is True
    assert second.text == first.text
    assert convenience_text == first.text


def test_scanned_or_empty_pdf_handled_gracefully(tmp_path: Path) -> None:
    blank_pdf = _make_pdf_bytes([""])
    download_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal download_calls
        download_calls += 1
        return httpx.Response(
            200,
            content=blank_pdf,
            headers={"content-type": "application/pdf"},
        )

    url = "https://web.mitsgwalior.in/images/scanned.pdf"

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service = PDFReaderService(cache_dir=tmp_path, client=client)
            first = await service.extract_pdf(url)
            second = await service.extract_pdf(url)
            return first, second

    first, second = asyncio.run(run_test())

    assert download_calls == 1
    assert first.status == "empty_or_scanned"
    assert first.text is None
    assert first.page_count == 1
    assert second.status == "empty_or_scanned"
    assert second.cached is True


def test_extract_notice_pdfs_handles_multiple_pdfs_and_partial_failures(tmp_path: Path) -> None:
    pdf_one = _make_pdf_bytes(["Fee Schedule for II Semester"])
    pdf_two = _make_pdf_bytes(["Fee Schedule for IV Semester"])

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("fee-2.pdf"):
            return httpx.Response(200, content=pdf_one, headers={"content-type": "application/pdf"})
        if request.url.path.endswith("fee-4.pdf"):
            return httpx.Response(200, content=pdf_two, headers={"content-type": "application/pdf"})
        return httpx.Response(200, content=b"%PDF-1.4\ncorrupted-bytes", headers={"content-type": "application/pdf"})

    notice = NoticeSummary(
        id="notice-fees",
        title="Payment of Academic Fees",
        published_date=datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc),
        category="Academic",
        pdf_urls=[
            "https://web.mitsgwalior.in/images/fee-2.pdf",
            "https://web.mitsgwalior.in/images/fee-2.pdf",  # duplicate URL should be deduplicated
            "https://web.mitsgwalior.in/images/corrupt.pdf",
            "https://web.mitsgwalior.in/images/fee-4.pdf",
        ],
        has_pdf=True,
    )

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service = PDFReaderService(cache_dir=tmp_path, client=client)
            return await service.extract_notice_pdfs(notice)

    result = asyncio.run(run_test())

    assert result.notice_id == "notice-fees"
    assert len(result.documents) == 3
    assert [d.status for d in result.documents] == ["extracted", "invalid_pdf", "extracted"]
    assert result.combined_text is not None
    assert "[PDF: fee-2.pdf]" in result.combined_text
    assert "Fee Schedule for II Semester" in result.combined_text
    assert "[PDF: fee-4.pdf]" in result.combined_text
    assert "Fee Schedule for IV Semester" in result.combined_text


def test_validation_size_limits_and_download_failures(tmp_path: Path) -> None:
    valid_small_pdf = _make_pdf_bytes(["Small PDF"])
    oversized_pdf = valid_small_pdf + (b"0" * 2048)

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("html-disguise.pdf"):
            return httpx.Response(200, content=b"<html>Not a PDF</html>", headers={"content-type": "text/html"})
        if path.endswith("bad-magic.pdf"):
            return httpx.Response(200, content=b"NOT_A_PDF", headers={"content-type": "application/pdf"})
        if path.endswith("corrupt.pdf"):
            return httpx.Response(200, content=b"%PDF-1.7\nbroken", headers={"content-type": "application/pdf"})
        if path.endswith("too-big-header.pdf"):
            return httpx.Response(
                200,
                content=valid_small_pdf,
                headers={"content-type": "application/pdf", "content-length": "9999999"},
            )
        if path.endswith("too-big-stream.pdf"):
            return httpx.Response(200, content=oversized_pdf, headers={"content-type": "application/pdf"})
        if path.endswith("missing.pdf"):
            return httpx.Response(404, text="Not Found")
        if path.endswith("timeout.pdf"):
            raise httpx.ReadTimeout("Timed out", request=request)
        return httpx.Response(500)

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service = PDFReaderService(
                cache_dir=tmp_path,
                max_size_bytes=1024,
                client=client,
            )
            return {
                "invalid_url": await service.extract_pdf("file:///C:/secret.txt"),
                "html": await service.extract_pdf("https://web.mitsgwalior.in/html-disguise.pdf"),
                "bad_magic": await service.extract_pdf("https://web.mitsgwalior.in/bad-magic.pdf"),
                "corrupt": await service.extract_pdf("https://web.mitsgwalior.in/corrupt.pdf"),
                "too_big_header": await service.extract_pdf("https://web.mitsgwalior.in/too-big-header.pdf"),
                "too_big_stream": await service.extract_pdf("https://web.mitsgwalior.in/too-big-stream.pdf"),
                "not_found": await service.extract_pdf("https://web.mitsgwalior.in/missing.pdf"),
                "timeout": await service.extract_pdf("https://web.mitsgwalior.in/timeout.pdf"),
            }

    results = asyncio.run(run_test())

    assert results["invalid_url"].status == "invalid_url"
    assert results["html"].status == "invalid_pdf"
    assert results["bad_magic"].status == "invalid_pdf"
    assert results["corrupt"].status == "invalid_pdf"
    assert results["too_big_header"].status == "too_large"
    assert results["too_big_stream"].status == "too_large"
    assert results["not_found"].status == "download_failed"
    assert results["timeout"].status == "download_failed"
    assert all(res.text is None for res in results.values())
    # Ensure transient/error responses were not written into cache.
    assert list(tmp_path.glob("*.json")) == []
