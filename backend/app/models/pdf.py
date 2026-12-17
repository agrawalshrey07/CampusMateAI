from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

PDFExtractionStatus = Literal[
    "extracted",
    "empty_or_scanned",
    "not_modified",
    "invalid_url",
    "download_failed",
    "invalid_pdf",
    "too_large",
]


class PDFDocumentResult(BaseModel):
    """Structured result for downloading and extracting text from a single PDF."""

    url: str
    status: PDFExtractionStatus
    text: Optional[str] = None
    page_count: int = 0
    cached: bool = False
    content_sha256: Optional[str] = None
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    last_checked_at: Optional[datetime] = None
    error: Optional[str] = None


class NoticePDFExtractionResult(BaseModel):
    """Aggregated PDF extraction result for a notice with zero or more PDFs."""

    notice_id: str
    notice_title: str
    documents: list[PDFDocumentResult] = Field(default_factory=list)
    combined_text: Optional[str] = None
