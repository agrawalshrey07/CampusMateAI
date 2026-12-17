from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.models.pdf import PDFDocumentResult


class NoticeSummary(BaseModel):
    """Schema representing a college notice item."""

    id: str = Field(..., description="Unique identifier for the notice")
    title: str = Field(..., description="Notice headline")
    published_date: Optional[datetime] = Field(
        default=None,
        description="Timezone-aware UTC publication timestamp, or None if unavailable",
    )
    category: Optional[str] = Field(default=None, description="Notice category")
    department: Optional[str] = Field(default=None, description="Issuing department or category")
    link: Optional[str] = Field(default=None, description="Public URL to the notice page")
    source_url: Optional[str] = Field(default=None, description="Public URL to the notice or PDF")
    description: Optional[str] = Field(default=None, description="Cleaned notice description text")
    pdf_urls: list[str] = Field(default_factory=list, description="Extracted PDF attachment URLs")
    has_pdf: bool = Field(default=False, description="Whether the notice includes a PDF attachment")


class NoticeRecord(NoticeSummary):
    """Persisted notice record including extracted PDF text and sync metadata."""

    extracted_pdf_text: Optional[str] = Field(
        default=None,
        description="Combined extracted text across attached notice PDFs",
    )
    pdf_extraction_status: Literal[
        "none",
        "extracted",
        "partial",
        "empty_or_scanned",
        "failed",
    ] = Field(
        default="none",
        description="Aggregate PDF extraction status for this notice",
    )
    pdfs: list[PDFDocumentResult] = Field(
        default_factory=list,
        description="Per-PDF extraction records",
    )
    content_hash: str = Field(default="", description="Hash of notice metadata and PDF content")
    created_at: Optional[datetime] = Field(default=None, description="UTC timestamp when inserted")
    updated_at: Optional[datetime] = Field(default=None, description="UTC timestamp when last updated")
    last_synced_at: Optional[datetime] = Field(default=None, description="UTC timestamp of last sync")


class NoticeListResponse(BaseModel):
    """Response payload for notice listing endpoints."""

    status: str = "ok"
    message: str
    total: int = 0
    limit: Optional[int] = None
    offset: int = 0
    items: list[NoticeSummary] = Field(default_factory=list)


class NoticeSyncResponse(BaseModel):
    """Response payload for explicit MITS notice synchronization."""

    status: str = "ok"
    message: str
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    pdfs_extracted: int = 0
    pdfs_reused: int = 0
    pdfs_revalidated_not_modified: int = 0
    pdfs_deferred: int = 0
    deadlines_extracted: int = 0


class NoticeDetailResponse(BaseModel):
    """Response payload for a single persisted notice with extracted PDF content."""

    status: str = "ok"
    notice: NoticeRecord
