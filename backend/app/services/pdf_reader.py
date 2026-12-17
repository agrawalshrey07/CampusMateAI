import asyncio
import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Literal, Optional, Sequence
from urllib.parse import unquote, urlparse

import httpx
import pymupdf

from app.core.config import Settings, get_settings
from app.models.notice import NoticeSummary
from app.models.pdf import NoticePDFExtractionResult, PDFDocumentResult

logger = logging.getLogger(__name__)

_BLOCKED_CONTENT_TYPE_PREFIXES = ("text/", "image/", "audio/", "video/")
_BLOCKED_CONTENT_TYPES = frozenset(
    {
        "application/json",
        "application/xml",
        "application/xhtml+xml",
        "application/javascript",
    }
)
_INLINE_WHITESPACE_RE = re.compile(r"[^\S\n]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


class _PDFValidationError(Exception):
    """Internal error carrying a typed PDFDocumentResult failure status."""

    def __init__(self, status: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class _PDFNotModified(Exception):
    """Internal signal raised when upstream returns HTTP 304 Not Modified."""

    def __init__(self, etag: Optional[str], last_modified: Optional[str]) -> None:
        super().__init__("Not Modified")
        self.etag = etag
        self.last_modified = last_modified


def validate_pdf_url(pdf_url: str) -> Optional[str]:
    """Validate and normalize an HTTP(S) PDF URL; return None if invalid."""
    if not isinstance(pdf_url, str):
        return None
    cleaned = pdf_url.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        return None

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None

    return parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
    ).geturl()


def _is_blocked_content_type(raw_content_type: Optional[str]) -> bool:
    if not raw_content_type:
        return False
    mime = raw_content_type.split(";", 1)[0].strip().lower()
    if not mime:
        return False
    if mime.startswith(_BLOCKED_CONTENT_TYPE_PREFIXES):
        return True
    return mime in _BLOCKED_CONTENT_TYPES


def _clean_extracted_text(raw_text: str) -> str:
    lines = [_INLINE_WHITESPACE_RE.sub(" ", line).strip() for line in raw_text.splitlines()]
    joined = "\n".join(lines)
    return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> tuple[Optional[str], int]:
    """Validate magic bytes and extract plain text from PDF bytes using PyMuPDF.

    Returns (cleaned_text_or_none_if_empty_or_scanned, page_count).
    Raises ValueError for non-PDF, encrypted, or corrupted PDF payloads.
    """
    if not pdf_bytes:
        raise ValueError("PDF payload is empty.")

    if b"%PDF-" not in pdf_bytes[:1024]:
        raise ValueError("Missing %PDF- header signature.")

    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            if doc.needs_pass:
                raise ValueError("PDF is encrypted and requires a password.")
            page_count = doc.page_count
            if page_count <= 0:
                raise ValueError("PDF contains zero pages.")

            page_texts: list[str] = []
            for page in doc:
                text = _clean_extracted_text(page.get_text("text") or "")
                if text:
                    page_texts.append(text)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Corrupted or unreadable PDF: {exc}") from exc

    combined = "\n\n".join(page_texts).strip()
    return (combined or None), page_count


def _filename_from_url(url: str) -> str:
    path = urlparse(url).path
    name = unquote(Path(path).name)
    return name or url


def combine_pdf_texts(documents: Sequence[PDFDocumentResult]) -> Optional[str]:
    """Combine extracted text across one or more PDF documents."""
    extracted_docs = [doc for doc in documents if doc.text]
    if not extracted_docs:
        return None
    if len(documents) == 1:
        return extracted_docs[0].text
    sections = [
        f"[PDF: {_filename_from_url(doc.url)}]\n{doc.text}"
        for doc in extracted_docs
    ]
    return "\n\n---\n\n".join(sections)


def compute_aggregate_pdf_status(
    documents: Sequence[PDFDocumentResult],
) -> Literal["none", "extracted", "partial", "empty_or_scanned", "failed"]:
    """Compute an aggregate extraction status across a notice's PDF documents."""
    if not documents:
        return "none"
    statuses = {doc.status for doc in documents}
    has_extracted = "extracted" in statuses
    has_scanned = "empty_or_scanned" in statuses
    has_failure = bool(statuses & {"invalid_url", "download_failed", "invalid_pdf", "too_large"})

    if has_extracted and not has_failure and not has_scanned:
        return "extracted"
    if has_extracted:
        return "partial"
    if has_scanned and not has_failure:
        return "empty_or_scanned"
    if has_scanned:
        return "partial"
    return "failed"


class PDFReaderService:
    """Service for safely downloading, validating, caching, and extracting PDF text."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        cache_dir: Optional[Path | str] = None,
        max_size_bytes: Optional[int] = None,
        timeout_seconds: Optional[int] = None,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        resolved_settings = settings or get_settings()
        self.cache_dir = Path(cache_dir) if cache_dir is not None else Path(resolved_settings.pdf_cache_dir)
        self.max_size_bytes = (
            max_size_bytes if max_size_bytes is not None else resolved_settings.pdf_max_size_bytes
        )
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else resolved_settings.request_timeout_seconds
        )
        self._client = client
        self._url_locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, url: str) -> asyncio.Lock:
        lock = self._url_locks.get(url)
        if lock is None:
            lock = asyncio.Lock()
            self._url_locks[url] = lock
        return lock

    def _cache_path(self, normalized_url: str) -> Path:
        digest = hashlib.sha256(normalized_url.encode("utf-8")).hexdigest()
        return self.cache_dir / f"{digest}.json"

    def _read_cache(self, normalized_url: str) -> Optional[PDFDocumentResult]:
        path = self._cache_path(normalized_url)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            status = data.get("status")
            if status not in {"extracted", "empty_or_scanned"}:
                return None
            return PDFDocumentResult(
                url=normalized_url,
                status=status,
                text=data.get("text"),
                page_count=int(data.get("page_count", 0)),
                cached=True,
                content_sha256=data.get("content_sha256"),
                etag=data.get("etag"),
                last_modified=data.get("last_modified"),
            )
        except (OSError, ValueError, TypeError) as exc:
            logger.warning("Ignoring unreadable PDF cache entry %s: %s", path, exc)
            return None

    def _write_cache(self, result: PDFDocumentResult) -> None:
        if result.status not in {"extracted", "empty_or_scanned"}:
            return
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            target = self._cache_path(result.url)
            tmp_target = target.with_suffix(".json.tmp")
            payload = {
                "url": result.url,
                "status": result.status,
                "text": result.text,
                "page_count": result.page_count,
                "content_sha256": result.content_sha256,
                "etag": result.etag,
                "last_modified": result.last_modified,
            }
            tmp_target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp_target.replace(target)
        except OSError as exc:
            logger.warning("Failed to write PDF cache for %s: %s", result.url, exc)

    async def _download_pdf_bytes(
        self,
        client: httpx.AsyncClient,
        url: str,
        etag: Optional[str] = None,
        last_modified: Optional[str] = None,
    ) -> tuple[bytes, Optional[str], Optional[str]]:
        headers: dict[str, str] = {}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified

        async with client.stream("GET", url, headers=headers or None) as response:
            if response.status_code == 304:
                raise _PDFNotModified(
                    etag=response.headers.get("etag") or etag,
                    last_modified=response.headers.get("last-modified") or last_modified,
                )

            response.raise_for_status()

            content_type = response.headers.get("content-type")
            if _is_blocked_content_type(content_type):
                raise _PDFValidationError(
                    "invalid_pdf",
                    f"Unexpected content-type '{content_type}' for PDF URL.",
                )

            raw_length = response.headers.get("content-length")
            if raw_length is not None:
                try:
                    declared_size = int(raw_length)
                except ValueError:
                    declared_size = None
                if declared_size is not None and declared_size > self.max_size_bytes:
                    raise _PDFValidationError(
                        "too_large",
                        f"PDF size ({declared_size} bytes) exceeds limit ({self.max_size_bytes} bytes).",
                    )

            chunks: list[bytes] = []
            total_bytes = 0
            async for chunk in response.aiter_bytes():
                total_bytes += len(chunk)
                if total_bytes > self.max_size_bytes:
                    raise _PDFValidationError(
                        "too_large",
                        f"PDF stream exceeded maximum size ({self.max_size_bytes} bytes).",
                    )
                chunks.append(chunk)

            resp_etag = response.headers.get("etag")
            resp_last_modified = response.headers.get("last-modified")

        return b"".join(chunks), resp_etag, resp_last_modified

    async def _fetch_and_extract_uncached(
        self,
        url: str,
        etag: Optional[str] = None,
        last_modified: Optional[str] = None,
    ) -> PDFDocumentResult:
        try:
            if self._client is not None:
                pdf_bytes, resp_etag, resp_last_modified = await self._download_pdf_bytes(
                    self._client,
                    url,
                    etag=etag,
                    last_modified=last_modified,
                )
            else:
                async with httpx.AsyncClient(
                    timeout=self.timeout_seconds,
                    follow_redirects=True,
                    headers={"User-Agent": "CampusMateAI/0.1 (+https://web.mitsgwalior.in/)"},
                ) as client:
                    pdf_bytes, resp_etag, resp_last_modified = await self._download_pdf_bytes(
                        client,
                        url,
                        etag=etag,
                        last_modified=last_modified,
                    )
        except _PDFNotModified as not_mod:
            return PDFDocumentResult(
                url=url,
                status="not_modified",
                etag=not_mod.etag,
                last_modified=not_mod.last_modified,
            )
        except _PDFValidationError as exc:
            logger.warning("PDF validation failed for %s: %s", url, exc.message)
            return PDFDocumentResult(url=url, status=exc.status, error=exc.message)  # type: ignore[arg-type]
        except httpx.HTTPError as exc:
            logger.warning("Failed to download PDF %s: %s", url, exc)
            return PDFDocumentResult(url=url, status="download_failed", error=str(exc))

        content_sha256 = hashlib.sha256(pdf_bytes).hexdigest()

        try:
            text, page_count = await asyncio.to_thread(extract_text_from_pdf_bytes, pdf_bytes)
        except ValueError as exc:
            logger.warning("Failed to parse PDF %s: %s", url, exc)
            return PDFDocumentResult(
                url=url,
                status="invalid_pdf",
                content_sha256=content_sha256,
                error=str(exc),
            )

        status: Literal["extracted", "empty_or_scanned"] = (
            "empty_or_scanned" if text is None else "extracted"
        )
        result = PDFDocumentResult(
            url=url,
            status=status,
            text=text,
            page_count=page_count,
            cached=False,
            content_sha256=content_sha256,
            etag=resp_etag,
            last_modified=resp_last_modified,
        )
        self._write_cache(result)
        return result

    async def extract_pdf(
        self,
        pdf_url: str,
        force_refresh: bool = False,
        etag: Optional[str] = None,
        last_modified: Optional[str] = None,
    ) -> PDFDocumentResult:
        """Download, validate, extract, and cache text for a single PDF URL."""
        normalized_url = validate_pdf_url(pdf_url)
        if normalized_url is None:
            return PDFDocumentResult(
                url=str(pdf_url),
                status="invalid_url",
                error="Invalid or unsupported PDF URL.",
            )

        lock = self._get_lock(normalized_url)
        async with lock:
            if not force_refresh:
                cached = self._read_cache(normalized_url)
                if cached is not None:
                    return cached
            return await self._fetch_and_extract_uncached(
                normalized_url,
                etag=etag,
                last_modified=last_modified,
            )

    async def extract_text_from_url(self, pdf_url: str) -> Optional[str]:
        """Download a PDF from a public URL and return extracted plain text, or None."""
        result = await self.extract_pdf(pdf_url)
        return result.text

    async def extract_pdfs_for_urls(
        self,
        pdf_urls: Sequence[str],
        force_refresh: bool = False,
    ) -> list[PDFDocumentResult]:
        """Extract text from a sequence of PDF URLs, deduplicating URLs while preserving order."""
        unique_urls: list[str] = []
        seen: set[str] = set()
        for raw_url in pdf_urls:
            key = validate_pdf_url(raw_url) or str(raw_url)
            if key not in seen:
                seen.add(key)
                unique_urls.append(raw_url)

        if not unique_urls:
            return []

        return list(
            await asyncio.gather(
                *(self.extract_pdf(url, force_refresh=force_refresh) for url in unique_urls)
            )
        )

    async def extract_notice_pdfs(self, notice: NoticeSummary) -> NoticePDFExtractionResult:
        """Download and extract text for all PDFs attached to a NoticeSummary."""
        documents = await self.extract_pdfs_for_urls(notice.pdf_urls)
        return NoticePDFExtractionResult(
            notice_id=notice.id,
            notice_title=notice.title,
            documents=documents,
            combined_text=combine_pdf_texts(documents),
        )
