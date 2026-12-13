from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.config import Settings, get_settings
from app.db.database import DatabaseManager
from app.db.notice_repository import NoticeRepository
from app.models.notice import NoticeDetailResponse, NoticeListResponse, NoticeSummary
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


def get_notice_sync_service(
    settings: Settings = Depends(get_settings),
    fetcher: NoticeFetcherService = Depends(get_notice_fetcher_service),
    pdf_reader: PDFReaderService = Depends(get_pdf_reader_service),
    repository: NoticeRepository = Depends(get_notice_repository),
) -> NoticeSyncService:
    """Provide a configured NoticeSyncService instance."""
    return NoticeSyncService(
        fetcher=fetcher,
        pdf_reader=pdf_reader,
        repository=repository,
        revalidation_interval=timedelta(hours=settings.pdf_revalidation_interval_hours),
        max_pdf_revalidations_per_sync=settings.pdf_revalidation_batch_size,
    )


@router.get("", response_model=NoticeListResponse, summary="List synchronized college notices")
async def list_notices(
    start_date: Optional[date] = Query(default=None, description="Filter notices from this date (inclusive)"),
    end_date: Optional[date] = Query(default=None, description="Filter notices up to this date (inclusive)"),
    category: Optional[str] = Query(default=None, description="Filter notices by category name"),
    search: Optional[str] = Query(
        default=None,
        description="Search keyword across notice title, description, and extracted PDF text",
    ),
    sync_service: NoticeSyncService = Depends(get_notice_sync_service),
) -> NoticeListResponse:
    """Synchronize MITS Gwalior RSS notices with SQLite and return filtered notices."""
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date cannot be greater than end_date.",
        )

    records, sync_result = await sync_service.sync_and_query(
        start_date=start_date,
        end_date=end_date,
        category=category,
        search=search,
    )
    items = [NoticeSummary.model_validate(record.model_dump()) for record in records]
    return NoticeListResponse(
        status="ok",
        message=(
            f"Returned {len(items)} notice(s) "
            f"(synced: {sync_result.inserted} new, {sync_result.updated} updated, "
            f"{sync_result.unchanged} unchanged)."
        ),
        total=len(items),
        items=items,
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
