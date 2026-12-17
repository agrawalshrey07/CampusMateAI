from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Incoming chat query from the CampusMate AI frontend."""

    query: str = Field(..., min_length=1, max_length=2000, description="User question")
    start_date: Optional[date] = Field(default=None, description="Optional notice filter start date")
    end_date: Optional[date] = Field(default=None, description="Optional notice filter end date")
    category: Optional[str] = Field(default=None, description="Optional notice category filter")


class NoticeCitation(BaseModel):
    """Structured citation metadata for a notice referenced in a chat answer."""

    id: str
    title: str
    published_date: Optional[datetime] = None
    category: Optional[str] = None
    department: Optional[str] = None
    source_url: Optional[str] = None
    pdf_urls: list[str] = Field(default_factory=list)
    has_pdf: bool = False


class ChatResponse(BaseModel):
    """Structured chatbot response payload."""

    status: str = "ok"
    answer: str
    sources: list[str] = Field(default_factory=list)
    citations: list[NoticeCitation] = Field(default_factory=list)
    matched_notices: int = 0
    gemini_configured: bool = False
