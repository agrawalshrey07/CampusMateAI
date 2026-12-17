from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from app.api.v1.endpoints.notices import (
    get_deadline_repository,
    get_notice_sync_service,
)
from app.db.deadline_repository import DeadlineRepository
from app.models.deadline import (
    DeadlineExtractionResponse,
    DeadlineListResponse,
    DeadlineStatus,
)
from app.services.notice_sync import NoticeSyncService

router = APIRouter()

_STATUS_ALIASES: dict[str, DeadlineStatus] = {
    "upcoming": "Upcoming",
    "due soon": "Due Soon",
    "due_soon": "Due Soon",
    "duesoon": "Due Soon",
    "expired": "Expired",
}


def _normalize_status_filter(raw_status: Optional[str]) -> Optional[DeadlineStatus]:
    if raw_status is None or not raw_status.strip():
        return None
    normalized = _STATUS_ALIASES.get(raw_status.strip().lower())
    if normalized is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid deadline status. Allowed values: Upcoming, Due Soon, Expired.",
        )
    return normalized


async def _execute_deadline_extraction(
    sync_service: NoticeSyncService,
    sync_notices: bool,
) -> tuple[int, int, int]:
    if sync_notices:
        sync_res = await sync_service.sync_notices()
        notices_processed = sync_res.inserted + sync_res.updated
        extracted = sync_res.deadlines_extracted
        extra_notices, extra_extracted, removed = await sync_service.process_unprocessed_deadlines()
        return notices_processed + extra_notices, extracted + extra_extracted, removed
    return await sync_service.process_unprocessed_deadlines()


@router.get("", response_model=DeadlineListResponse, summary="List extracted notice deadlines")
async def list_deadlines(
    category: Optional[str] = Query(
        default=None,
        description="Filter deadlines by notice category or frontend alias",
    ),
    status: Optional[str] = Query(
        default=None,
        description="Filter deadlines by status (Upcoming, Due Soon, or Expired)",
    ),
    limit: Optional[int] = Query(
        default=50,
        ge=1,
        le=200,
        description="Maximum number of deadlines to return",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Number of matching deadlines to skip",
    ),
    deadline_repository: DeadlineRepository = Depends(get_deadline_repository),
) -> DeadlineListResponse:
    """Read extracted submission deadlines directly from SQLite (fast and read-only)."""
    normalized_status = _normalize_status_filter(status)

    as_of_date = datetime.now().date()
    items, total = deadline_repository.list_deadlines(
        category=category,
        status=normalized_status,
        limit=limit,
        offset=offset,
        today=as_of_date,
    )

    return DeadlineListResponse(
        status="ok",
        message=f"Returned {len(items)} of {total} deadline(s).",
        total=total,
        limit=limit,
        offset=offset,
        as_of_date=as_of_date,
        items=items,
    )


@router.post(
    "/extract",
    response_model=DeadlineExtractionResponse,
    summary="Extract and deduplicate deadlines from notices",
)
async def extract_deadlines(
    background_tasks: BackgroundTasks,
    sync_notices: bool = Query(
        default=False,
        description="Also synchronize MITS RSS notices before extracting deadlines",
    ),
    background: bool = Query(
        default=False,
        description="Run deadline extraction asynchronously in the background",
    ),
    deadline_repository: DeadlineRepository = Depends(get_deadline_repository),
    sync_service: NoticeSyncService = Depends(get_notice_sync_service),
) -> DeadlineExtractionResponse:
    """Extract deadlines for unprocessed notices and remove cross-notice duplicates."""
    if background:
        pending = deadline_repository.count_unprocessed_notices()
        background_tasks.add_task(_execute_deadline_extraction, sync_service, sync_notices)
        return DeadlineExtractionResponse(
            status="accepted",
            message=f"Scheduled deadline extraction in the background ({pending} pending notice(s)).",
            notices_processed=0,
            deadlines_extracted=0,
            duplicates_removed=0,
        )

    processed, extracted, removed = await _execute_deadline_extraction(
        sync_service=sync_service,
        sync_notices=sync_notices,
    )
    return DeadlineExtractionResponse(
        status="ok",
        message=(
            f"Processed {processed} notice(s): extracted {extracted} deadline(s), "
            f"removed {removed} duplicate(s)."
        ),
        notices_processed=processed,
        deadlines_extracted=extracted,
        duplicates_removed=removed,
    )
