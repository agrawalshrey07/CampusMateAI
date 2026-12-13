from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class NoticeSummary(BaseModel):
    """Schema representing a college notice item."""

    id: str = Field(..., description="Unique identifier for the notice")
    title: str = Field(..., description="Notice headline")
    published_date: date = Field(..., description="Date the notice was published")
    department: Optional[str] = Field(default=None, description="Issuing department or office")
    source_url: Optional[str] = Field(default=None, description="Public URL to the notice or PDF")
    has_pdf: bool = Field(default=False, description="Whether the notice includes a PDF attachment")


class NoticeListResponse(BaseModel):
    """Response payload for notice listing endpoints."""

    status: str = "scaffold"
    message: str
    total: int = 0
    items: list[NoticeSummary] = Field(default_factory=list)
