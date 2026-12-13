from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.models.notice import NoticeListResponse
from app.services.notice_fetcher import NoticeFetcherService

router = APIRouter()


@router.get("", response_model=NoticeListResponse, summary="List college notices (scaffold)")
async def list_notices(
    start_date: Optional[date] = Query(default=None, description="Filter notices from this date"),
    end_date: Optional[date] = Query(default=None, description="Filter notices up to this date"),
    settings: Settings = Depends(get_settings),
) -> NoticeListResponse:
    """Return scaffold response for college notice fetching and date filtering."""
    service = NoticeFetcherService(settings)
    items = await service.fetch_notices(start_date=start_date, end_date=end_date)
    return NoticeListResponse(
        status="scaffold",
        message="Notice fetching and PDF extraction are planned for the next phase.",
        total=len(items),
        items=items,
    )
