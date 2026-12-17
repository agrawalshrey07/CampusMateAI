from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

DeadlineStatus = Literal["Upcoming", "Due Soon", "Expired"]


class ExtractedDeadline(BaseModel):
    """Validated submission deadline extracted from a notice and its PDFs."""

    title: str = Field(..., min_length=1, max_length=300)
    due_date: date
    description: Optional[str] = None
    extraction_source: Literal["gemini", "rule"] = "rule"


class DeadlineItem(BaseModel):
    """API representation of a persisted notice deadline with dynamic status."""

    id: str
    notice_id: str
    title: str
    due_date: date
    days_remaining: int
    category: Optional[str] = None
    status: DeadlineStatus
    description: Optional[str] = None
    source_notice_title: str
    source_url: Optional[str] = None
    pdf_urls: list[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DeadlineListResponse(BaseModel):
    """Response payload for GET /api/v1/deadlines."""

    status: str = "ok"
    message: str
    total: int = 0
    limit: Optional[int] = None
    offset: int = 0
    as_of_date: date
    items: list[DeadlineItem] = Field(default_factory=list)


class DeadlineExtractionResponse(BaseModel):
    """Response payload for explicit or background deadline extraction."""

    status: str = "ok"
    message: str
    notices_processed: int = 0
    deadlines_extracted: int = 0
    duplicates_removed: int = 0
