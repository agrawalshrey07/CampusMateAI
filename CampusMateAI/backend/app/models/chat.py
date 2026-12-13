from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Incoming chat query from the CampusMate AI frontend."""

    query: str = Field(..., min_length=1, max_length=2000, description="User question")
    start_date: Optional[date] = Field(default=None, description="Optional notice filter start date")
    end_date: Optional[date] = Field(default=None, description="Optional notice filter end date")


class ChatResponse(BaseModel):
    """Structured chatbot response payload."""

    status: str = "scaffold"
    answer: str
    sources: list[str] = Field(default_factory=list)
    gemini_configured: bool = False
