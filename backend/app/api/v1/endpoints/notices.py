from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.v1.deps import get_gemini_service
from app.core.config import Settings, get_settings
from app.db.database import DatabaseManager
from app.db.deadline_repository import DeadlineRepository
from app.db.notice_repository import NoticeRepository
from app.models.notice import (
    NoticeDetailResponse,
    NoticeListResponse,
    NoticeSummary,
    NoticeSyncResponse,
)
from app.services.deadline_extractor import DeadlineExtractorService
from app.services.gemini_service import GeminiService
from app.services.notice_fetcher import NoticeFetcherService
from app.services.notice_sync import NoticeSyncService
from app.services.pdf_reader import PDFReaderService

router = APIRouter()


def get_notice_fetcher_service(
    settings: Settings = Depends(get_settings),
) -> NoticeFetcherService:
    """Provide a configured NoticeFetcherService instance."""
    return NoticeFetcherService(settings)


def get_pdf_reader_service(
    settings: Settings = Depends(get_settings),
) -> PDFReaderService:
    """Provide a configured PDFReaderService instance."""
    return PDFReaderService(settings)


def get_notice_repository(
    settings: Settings = Depends(get_settings),
) -> NoticeRepository:
    """Provide a configured NoticeRepository backed by SQLite."""
    return NoticeRepository(DatabaseManager(settings.database_path))


def get_deadline_repository(
    settings: Settings = Depends(get_settings),
    repository: NoticeRepository = Depends(get_notice_repository),
) -> DeadlineRepository:
    """Provide a configured DeadlineRepository sharing the active SQLite database."""
    return DeadlineRepository(
        db_manager=repository.db,
        due_soon_days=settings.deadline_due_soon_days,
    )


def get_deadline_extractor_service(
    gemini_service: GeminiService = Depends(get_gemini_service),
) -> DeadlineExtractorService:
    """Provide a configured DeadlineExtractorService instance."""
    return DeadlineExtractorService(gemini_service=gemini_service)


def get_notice_sync_service(
    settings: Settings = Depends(get_settings),
    fetcher: NoticeFetcherService = Depends(get_notice_fetcher_service),
    pdf_reader: PDFReaderService = Depends(get_pdf_reader_service),
    repository: NoticeRepository = Depends(get_notice_repository),
    deadline_extractor: DeadlineExtractorService = Depends(get_deadline_extractor_service),
    deadline_repository: DeadlineRepository = Depends(get_deadline_repository),
) -> NoticeSyncService:
    """Provide a configured NoticeSyncService instance."""
    return NoticeSyncService(
        fetcher=fetcher,
        pdf_reader=pdf_reader,
        repository=repository,
        revalidation_interval=timedelta(hours=settings.pdf_revalidation_interval_hours),
        max_pdf_revalidations_per_sync=settings.pdf_revalidation_batch_size,
        deadline_extractor=deadline_extractor,
        deadline_repository=deadline_repository,
    )


@router.get("", response_model=NoticeListResponse, summary="List persisted college notices")
async def list_notices(
    start_date: Optional[date] = Query(default=None, description="Filter notices from this date (inclusive)"),
    end_date: Optional[date] = Query(default=None, description="Filter notices up to this date (inclusive)"),
    category: Optional[str] = Query(default=None, description="Filter notices by category name or frontend alias"),
    search: Optional[str] = Query(
        default=None,
        description="Search keyword across notice title, description, and extracted PDF text",
    ),
    limit: Optional[int] = Query(
        default=None,
        ge=1,
        le=200,
        description="Maximum number of notices to return",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Number of matching notices to skip",
    ),
    sync: Optional[bool] = Query(
        default=None,
        description=(
            "Synchronize MITS Gwalior RSS feeds before reading from SQLite. "
            "When omitted, reads directly from SQLite if populated and syncs once only on an empty database."
        ),
    ),
    repository: NoticeRepository = Depends(get_notice_repository),
    sync_service: NoticeSyncService = Depends(get_notice_sync_service),
) -> NoticeListResponse:
    """Read filtered notices from SQLite, separated from explicit RSS synchronization."""
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date cannot be greater than end_date.",
        )

    should_sync = sync if sync is not None else repository.count_notices() == 0
    sync_suffix = ""
    if should_sync:
        sync_result = await sync_service.sync_notices()
        sync_suffix = (
            f" (synced: {sync_result.inserted} new, {sync_result.updated} updated, "
            f"{sync_result.unchanged} unchanged)"
        )

    total = repository.count_filtered_notices(
        start_date=start_date,
        end_date=end_date,
        category=category,
        search_query=search,
    )
    if search and search.strip():
        records = repository.search_notices(
            query=search,
            start_date=start_date,
            end_date=end_date,
            category=category,
            limit=limit,
            offset=offset,
        )
    else:
        records = repository.list_notices(
            start_date=start_date,
            end_date=end_date,
            category=category,
            limit=limit,
            offset=offset,
        )

    items = [NoticeSummary.model_validate(record.model_dump()) for record in records]
    return NoticeListResponse(
        status="ok",
        message=f"Returned {len(items)} of {total} notice(s){sync_suffix}.",
        total=total,
        limit=limit,
        offset=offset,
        items=items,
    )


@router.post("/sync", response_model=NoticeSyncResponse, summary="Synchronize MITS notices")
async def sync_notices(
    verify_pdf_changes: bool = Query(
        default=False,
        description="Force conditional HTTP revalidation of cached notice PDFs",
    ),
    sync_service: NoticeSyncService = Depends(get_notice_sync_service),
) -> NoticeSyncResponse:
    """Fetch latest MITS Gwalior RSS notices and extract PDFs into SQLite."""
    result = await sync_service.sync_notices(verify_pdf_changes=verify_pdf_changes)
    return NoticeSyncResponse(
        status="ok",
        message=(
            f"Synchronized {result.fetched} notice(s): "
            f"{result.inserted} new, {result.updated} updated, {result.unchanged} unchanged."
        ),
        fetched=result.fetched,
        inserted=result.inserted,
        updated=result.updated,
        unchanged=result.unchanged,
        pdfs_extracted=result.pdfs_extracted,
        pdfs_reused=result.pdfs_reused,
        pdfs_revalidated_not_modified=result.pdfs_revalidated_not_modified,
        pdfs_deferred=result.pdfs_deferred,
        deadlines_extracted=result.deadlines_extracted,
    )


@router.get("/{notice_id}", response_model=NoticeDetailResponse, summary="Get notice details")
async def get_notice_detail(
    notice_id: str,
    repository: NoticeRepository = Depends(get_notice_repository),
) -> NoticeDetailResponse:
    """Retrieve a single persisted notice along with its extracted PDF text."""
    record = repository.get_notice_by_id(notice_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Notice '{notice_id}' not found.")
    return NoticeDetailResponse(status="ok", notice=record)
