import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import logging
from typing import Optional

from app.db.deadline_repository import DeadlineRepository
from app.db.notice_repository import NoticeRepository
from app.models.notice import NoticeRecord, NoticeSummary
from app.models.pdf import PDFDocumentResult
from app.services.deadline_extractor import DeadlineExtractorService
from app.services.notice_fetcher import NoticeFetcherService
from app.services.pdf_reader import (
    PDFReaderService,
    combine_pdf_texts,
    compute_aggregate_pdf_status,
    validate_pdf_url,
)

logger = logging.getLogger(__name__)

_RETRYABLE_PDF_STATUSES = frozenset(
    {"invalid_url", "download_failed", "invalid_pdf", "too_large"}
)
_DEFINITIVE_PDF_STATUSES = frozenset({"extracted", "empty_or_scanned"})
_DEFAULT_REVALIDATION_INTERVAL = timedelta(hours=24)
_DEFAULT_MAX_REVALIDATIONS_PER_SYNC = 10


@dataclass(frozen=True)
class SyncResult:
    """Summary metrics from synchronizing RSS notices into SQLite."""

    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    pdfs_extracted: int = 0
    pdfs_reused: int = 0
    pdfs_revalidated_not_modified: int = 0
    pdfs_deferred: int = 0
    deadlines_extracted: int = 0


def compute_notice_content_hash(
    notice: NoticeSummary,
    pdfs: list[PDFDocumentResult],
) -> str:
    """Compute a deterministic hash over notice metadata and extracted PDF content."""
    payload = {
        "title": notice.title,
        "description": notice.description,
        "category": notice.category,
        "link": notice.link,
        "pdf_urls": notice.pdf_urls,
        "pdfs": [
            {
                "url": pdf.url,
                "status": pdf.status,
                "content_sha256": pdf.content_sha256,
                "text": pdf.text,
            }
            for pdf in pdfs
        ],
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class NoticeSyncService:
    """Synchronizes MITS Gwalior RSS notices and extracted PDF text into SQLite."""

    def __init__(
        self,
        fetcher: NoticeFetcherService,
        pdf_reader: PDFReaderService,
        repository: NoticeRepository,
        revalidation_interval: Optional[timedelta] = None,
        max_pdf_revalidations_per_sync: Optional[int] = None,
        deadline_extractor: Optional[DeadlineExtractorService] = None,
        deadline_repository: Optional[DeadlineRepository] = None,
    ) -> None:
        self.fetcher = fetcher
        self.pdf_reader = pdf_reader
        self.repository = repository
        self.revalidation_interval = (
            revalidation_interval
            if revalidation_interval is not None
            else _DEFAULT_REVALIDATION_INTERVAL
        )
        self.max_pdf_revalidations_per_sync = (
            max_pdf_revalidations_per_sync
            if max_pdf_revalidations_per_sync is not None
            else _DEFAULT_MAX_REVALIDATIONS_PER_SYNC
        )
        self.deadline_extractor = deadline_extractor
        self.deadline_repository = deadline_repository

    async def _process_notice_deadlines(self, record: NoticeRecord, now: datetime) -> int:
        """Extract and store deadlines for a notice when deadline services are enabled."""
        if self.deadline_extractor is None or self.deadline_repository is None:
            return 0
        try:
            extracted = await self.deadline_extractor.extract_deadlines(record)
            return self.deadline_repository.save_deadlines_for_notice(
                notice=record,
                deadlines=extracted,
                processed_at=now,
            )
        except Exception as exc:
            logger.warning("Deadline extraction failed for notice %s: %s", record.id, exc)
            return 0

    async def process_unprocessed_deadlines(self, now: Optional[datetime] = None) -> tuple[int, int, int]:
        """Extract deadlines for persisted notices not yet processed at their current hash.

        Returns (notices_processed, deadlines_extracted, duplicates_removed).
        """
        if self.deadline_extractor is None or self.deadline_repository is None:
            return 0, 0, 0
        sync_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        unprocessed = self.deadline_repository.list_unprocessed_notices()
        total_saved = 0
        for notice in unprocessed:
            total_saved += await self._process_notice_deadlines(notice, sync_now)
        removed = self.deadline_repository.deduplicate_existing_deadlines()
        return len(unprocessed), total_saved, removed

    def _find_existing_notice(self, fetched: NoticeSummary) -> Optional[NoticeRecord]:
        existing = self.repository.get_notice_by_id(fetched.id)
        if existing is not None:
            return existing
        if fetched.link:
            existing = self.repository.get_notice_by_link(fetched.link)
            if existing is not None:
                return existing
        return self.repository.get_notice_by_title_and_date(
            title=fetched.title,
            published_date=fetched.published_date,
        )

    @staticmethod
    def _metadata_changed(fetched: NoticeSummary, existing: NoticeRecord) -> bool:
        return (
            fetched.title != existing.title
            or fetched.description != existing.description
            or fetched.category != existing.category
            or list(fetched.pdf_urls) != list(existing.pdf_urls)
        )

    def _is_pdf_due_for_revalidation(self, prev: PDFDocumentResult, now: datetime) -> bool:
        if self.revalidation_interval <= timedelta(0):
            return True
        if prev.last_checked_at is None:
            return True
        return (now - prev.last_checked_at) >= self.revalidation_interval

    @staticmethod
    def _index_existing_pdfs(existing: NoticeRecord) -> dict[str, PDFDocumentResult]:
        indexed: dict[str, PDFDocumentResult] = {}
        for pdf in existing.pdfs:
            indexed[pdf.url] = pdf
            norm = validate_pdf_url(pdf.url)
            if norm:
                indexed[norm] = pdf
        return indexed

    @staticmethod
    def _deduplicate_urls(pdf_urls: list[str]) -> list[str]:
        unique: list[str] = []
        seen: set[str] = set()
        for raw_url in pdf_urls:
            key = validate_pdf_url(raw_url) or raw_url
            if key not in seen:
                seen.add(key)
                unique.append(raw_url)
        return unique

    async def _resolve_pdfs_for_new_notice(
        self,
        fetched: NoticeSummary,
        now: datetime,
    ) -> tuple[list[PDFDocumentResult], int]:
        if not fetched.pdf_urls:
            return [], 0
        docs = await self.pdf_reader.extract_pdfs_for_urls(fetched.pdf_urls)
        stamped: list[PDFDocumentResult] = []
        extracted_count = 0
        for doc in docs:
            if doc.status in _DEFINITIVE_PDF_STATUSES:
                stamped.append(doc.model_copy(update={"last_checked_at": now}))
                if not doc.cached:
                    extracted_count += 1
            else:
                stamped.append(doc)
        return stamped, extracted_count

    async def _revalidate_single_pdf(
        self,
        raw_url: str,
        prev: PDFDocumentResult,
        now: datetime,
    ) -> tuple[PDFDocumentResult, bool, bool, bool]:
        """Run a conditional HTTP check for an existing PDF.

        Returns (resolved_doc, extracted_changed, reused, not_modified_304).
        """
        checked = await self.pdf_reader.extract_pdf(
            raw_url,
            force_refresh=True,
            etag=prev.etag,
            last_modified=prev.last_modified,
        )
        if checked.status == "not_modified":
            updated_prev = prev.model_copy(
                update={
                    "etag": checked.etag or prev.etag,
                    "last_modified": checked.last_modified or prev.last_modified,
                    "last_checked_at": now,
                }
            )
            return updated_prev, False, True, True

        if checked.status in _RETRYABLE_PDF_STATUSES:
            logger.warning(
                "Keeping previously extracted PDF for %s after %s: %s",
                raw_url,
                checked.status,
                checked.error,
            )
            return prev, False, True, False

        if (
            prev.content_sha256
            and checked.content_sha256 == prev.content_sha256
            and checked.status == prev.status
            and checked.text == prev.text
        ):
            updated_prev = prev.model_copy(
                update={
                    "etag": checked.etag or prev.etag,
                    "last_modified": checked.last_modified or prev.last_modified,
                    "last_checked_at": now,
                }
            )
            return updated_prev, False, True, False

        return checked.model_copy(update={"last_checked_at": now}), True, False, False

    async def _resolve_pdfs_for_existing_notice(
        self,
        fetched: NoticeSummary,
        existing: NoticeRecord,
        metadata_changed: bool,
        allowed_due_urls: set[str],
        now: datetime,
    ) -> tuple[list[PDFDocumentResult], list[PDFDocumentResult], int, int, int, int]:
        """Resolve PDFs for an existing notice.

        Returns (docs, revalidated_unchanged_docs, extracted, reused, not_modified, deferred).
        """
        unique_urls = self._deduplicate_urls(fetched.pdf_urls)
        if not unique_urls:
            return [], [], 0, 0, 0, 0

        existing_by_url = self._index_existing_pdfs(existing)
        slot_results: list[Optional[PDFDocumentResult]] = [None] * len(unique_urls)
        revalidated_unchanged: list[PDFDocumentResult] = []
        extracted_count = 0
        reused_count = 0
        not_modified_count = 0
        deferred_count = 0

        async def _fetch_initial_or_retry(idx: int, raw_url: str, is_retry: bool) -> None:
            nonlocal extracted_count
            fresh = await self.pdf_reader.extract_pdf(raw_url, force_refresh=is_retry)
            if fresh.status in _DEFINITIVE_PDF_STATUSES:
                fresh = fresh.model_copy(update={"last_checked_at": now})
                extracted_count += 1
            slot_results[idx] = fresh

        async def _run_revalidation(idx: int, raw_url: str, prev: PDFDocumentResult) -> None:
            nonlocal extracted_count, reused_count, not_modified_count
            doc, changed, reused, is_304 = await self._revalidate_single_pdf(raw_url, prev, now)
            slot_results[idx] = doc
            if changed:
                extracted_count += 1
            if reused:
                reused_count += 1
            if is_304:
                not_modified_count += 1
            if not changed and doc.last_checked_at == now:
                revalidated_unchanged.append(doc)

        tasks = []
        for idx, raw_url in enumerate(unique_urls):
            norm_url = validate_pdf_url(raw_url) or raw_url
            prev = existing_by_url.get(norm_url) or existing_by_url.get(raw_url)

            if prev is None or prev.status in _RETRYABLE_PDF_STATUSES:
                tasks.append(_fetch_initial_or_retry(idx, raw_url, prev is not None))
                continue

            if metadata_changed or norm_url in allowed_due_urls:
                tasks.append(_run_revalidation(idx, raw_url, prev))
                continue

            if self._is_pdf_due_for_revalidation(prev, now):
                deferred_count += 1
            slot_results[idx] = prev
            reused_count += 1

        if tasks:
            await asyncio.gather(*tasks)

        docs = [doc for doc in slot_results if doc is not None]
        return docs, revalidated_unchanged, extracted_count, reused_count, not_modified_count, deferred_count

    def _select_due_pdf_urls(
        self,
        existing_pairs: list[tuple[NoticeSummary, NoticeRecord, bool]],
        verify_pdf_changes: bool,
        now: datetime,
    ) -> set[str]:
        """Select up to max_pdf_revalidations_per_sync stalest due PDF URLs."""
        candidates: list[tuple[datetime, str]] = []
        seen_urls: set[str] = set()

        for fetched, existing, metadata_changed in existing_pairs:
            if metadata_changed:
                # Metadata-changed notices are always revalidated independently of the budget.
                continue
            existing_by_url = self._index_existing_pdfs(existing)
            for raw_url in self._deduplicate_urls(fetched.pdf_urls):
                norm_url = validate_pdf_url(raw_url) or raw_url
                if norm_url in seen_urls:
                    continue
                prev = existing_by_url.get(norm_url) or existing_by_url.get(raw_url)
                if prev is None or prev.status in _RETRYABLE_PDF_STATUSES:
                    continue
                if verify_pdf_changes or self._is_pdf_due_for_revalidation(prev, now):
                    seen_urls.add(norm_url)
                    candidates.append((prev.last_checked_at or datetime.min.replace(tzinfo=timezone.utc), norm_url))

        if verify_pdf_changes:
            return {url for _, url in candidates}

        if self.max_pdf_revalidations_per_sync <= 0:
            return set()

        # Prioritize the stalest PDFs first so all PDFs eventually revalidate across requests.
        candidates.sort(key=lambda item: item[0])
        return {url for _, url in candidates[: self.max_pdf_revalidations_per_sync]}

    async def sync_notices(
        self,
        verify_pdf_changes: bool = False,
        now: Optional[datetime] = None,
    ) -> SyncResult:
        """Fetch latest notices from MITS RSS feeds and synchronize them into SQLite."""
        fetched_notices = await self.fetcher.fetch_notices()
        sync_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)

        inserted = 0
        updated = 0
        unchanged = 0
        pdfs_extracted = 0
        pdfs_reused = 0
        pdfs_revalidated_not_modified = 0
        pdfs_deferred = 0
        deadlines_extracted = 0

        existing_pairs: list[tuple[NoticeSummary, NoticeRecord, bool]] = []
        new_notices: list[NoticeSummary] = []

        for fetched in fetched_notices:
            existing = self._find_existing_notice(fetched)
            if existing is None:
                new_notices.append(fetched)
            else:
                existing_pairs.append((fetched, existing, self._metadata_changed(fetched, existing)))

        allowed_due_urls = self._select_due_pdf_urls(
            existing_pairs=existing_pairs,
            verify_pdf_changes=verify_pdf_changes,
            now=sync_now,
        )

        for fetched in new_notices:
            docs, newly_extracted = await self._resolve_pdfs_for_new_notice(fetched, sync_now)
            pdfs_extracted += newly_extracted
            content_hash = compute_notice_content_hash(fetched, docs)
            record = NoticeRecord(
                **fetched.model_dump(),
                extracted_pdf_text=combine_pdf_texts(docs),
                pdf_extraction_status=compute_aggregate_pdf_status(docs),
                pdfs=docs,
                content_hash=content_hash,
                created_at=sync_now,
                updated_at=sync_now,
                last_synced_at=sync_now,
            )
            saved_record = self.repository.insert_notice(record)
            inserted += 1
            deadlines_extracted += await self._process_notice_deadlines(saved_record, sync_now)

        existing_resolutions = await asyncio.gather(
            *(
                self._resolve_pdfs_for_existing_notice(
                    fetched=fetched,
                    existing=existing,
                    metadata_changed=metadata_changed,
                    allowed_due_urls=allowed_due_urls,
                    now=sync_now,
                )
                for fetched, existing, metadata_changed in existing_pairs
            )
        )

        for (fetched, existing, _), (
            docs,
            revalidated_unchanged,
            newly_extracted,
            reused,
            not_modified,
            deferred,
        ) in zip(existing_pairs, existing_resolutions):
            pdfs_extracted += newly_extracted
            pdfs_reused += reused
            pdfs_revalidated_not_modified += not_modified
            pdfs_deferred += deferred

            # Preserve the original publication date from RSS once stored.
            preserved_pub_date = (
                existing.published_date if existing.published_date is not None else fetched.published_date
            )
            merged_summary = fetched.model_copy(update={"published_date": preserved_pub_date})
            new_hash = compute_notice_content_hash(merged_summary, docs)

            if new_hash == existing.content_hash and preserved_pub_date == existing.published_date:
                self.repository.touch_last_synced(existing.id, sync_now)
                for reval_doc in revalidated_unchanged:
                    self.repository.update_pdf_check_metadata(
                        notice_id=existing.id,
                        pdf_url=reval_doc.url,
                        last_checked_at=sync_now,
                        etag=reval_doc.etag,
                        last_modified=reval_doc.last_modified,
                    )
                if (
                    self.deadline_extractor is not None
                    and self.deadline_repository is not None
                    and not self.deadline_repository.is_notice_processed(existing.id, existing.content_hash)
                ):
                    deadlines_extracted += await self._process_notice_deadlines(existing, sync_now)
                unchanged += 1
                continue

            updated_record = NoticeRecord(
                id=existing.id,
                title=merged_summary.title,
                published_date=preserved_pub_date,
                category=merged_summary.category,
                department=merged_summary.department or merged_summary.category,
                link=existing.link or merged_summary.link,
                source_url=merged_summary.source_url,
                description=merged_summary.description,
                pdf_urls=list(merged_summary.pdf_urls),
                has_pdf=bool(merged_summary.pdf_urls),
                extracted_pdf_text=combine_pdf_texts(docs),
                pdf_extraction_status=compute_aggregate_pdf_status(docs),
                pdfs=docs,
                content_hash=new_hash,
                created_at=existing.created_at,
                updated_at=sync_now,
                last_synced_at=sync_now,
            )
            saved_updated = self.repository.update_notice(updated_record)
            updated += 1
            deadlines_extracted += await self._process_notice_deadlines(saved_updated, sync_now)

        if self.deadline_repository is not None:
            self.deadline_repository.deduplicate_existing_deadlines()

        return SyncResult(
            fetched=len(fetched_notices),
            inserted=inserted,
            updated=updated,
            unchanged=unchanged,
            pdfs_extracted=pdfs_extracted,
            pdfs_reused=pdfs_reused,
            pdfs_revalidated_not_modified=pdfs_revalidated_not_modified,
            pdfs_deferred=pdfs_deferred,
            deadlines_extracted=deadlines_extracted,
        )

    async def sync_and_query(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
        verify_pdf_changes: bool = False,
        now: Optional[datetime] = None,
    ) -> tuple[list[NoticeRecord], SyncResult]:
        """Synchronize RSS notices with SQLite, then query the latest stored records."""
        sync_result = await self.sync_notices(verify_pdf_changes=verify_pdf_changes, now=now)
        if search and search.strip():
            records = self.repository.search_notices(
                query=search,
                start_date=start_date,
                end_date=end_date,
                category=category,
                limit=limit,
                offset=offset,
            )
        else:
            records = self.repository.list_notices(
                start_date=start_date,
                end_date=end_date,
                category=category,
                limit=limit,
                offset=offset,
            )
        return records, sync_result
