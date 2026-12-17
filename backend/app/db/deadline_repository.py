from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re
import sqlite3
from typing import Optional, Sequence

from app.core.config import get_settings
from app.db.database import DatabaseManager
from app.db.notice_repository import NoticeRepository, resolve_category_filter
from app.models.deadline import DeadlineItem, DeadlineStatus, ExtractedDeadline
from app.models.notice import NoticeRecord

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_BOILERPLATE_TOKENS = frozenset(
    {
        "and",
        "apply",
        "application",
        "by",
        "date",
        "dated",
        "deadline",
        "for",
        "in",
        "last",
        "no",
        "notice",
        "of",
        "on",
        "submission",
        "submit",
        "the",
        "to",
    }
)


def _to_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _from_iso(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def compute_deadline_status(
    due_date: date,
    today: Optional[date] = None,
    due_soon_days: int = 7,
) -> tuple[DeadlineStatus, int]:
    """Compute (status, days_remaining) for a deadline relative to today."""
    ref_day = today or datetime.now().date()
    days_remaining = (due_date - ref_day).days
    if days_remaining < 0:
        return "Expired", days_remaining
    if days_remaining <= due_soon_days:
        return "Due Soon", days_remaining
    return "Upcoming", days_remaining


def normalize_deadline_title(title: str) -> str:
    """Normalize whitespace and casing for duplicate deadline detection."""
    return " ".join(title.strip().casefold().split())


def build_deadline_dedupe_key(due_date: date, title: str) -> str:
    """Build a deterministic deduplication key from due date and normalized title."""
    seed = f"{due_date.isoformat()}|{normalize_deadline_title(title)}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def build_deadline_id(notice_id: str, due_date: date, title: str) -> str:
    """Build a stable deadline ID tied to source notice, date, and title."""
    seed = f"{notice_id}|{due_date.isoformat()}|{normalize_deadline_title(title)}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def _all_tokens(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


def _specific_tokens(text: str) -> set[str]:
    return _all_tokens(text) - _BOILERPLATE_TOKENS


def are_cross_notice_duplicates(
    title_a: str,
    desc_a: Optional[str],
    notice_title_a: str,
    pdf_urls_a: Sequence[str],
    title_b: str,
    desc_b: Optional[str],
    notice_title_b: str,
    pdf_urls_b: Sequence[str],
) -> bool:
    """Determine whether two deadlines on the same due_date from different notices are duplicates.

    Preserves genuinely different deadlines that merely share a due date.
    """
    if normalize_deadline_title(title_a) == normalize_deadline_title(title_b):
        return True

    same_notice_title = (
        normalize_deadline_title(notice_title_a) == normalize_deadline_title(notice_title_b)
    )
    shared_pdfs = bool(set(pdf_urls_a) & set(pdf_urls_b)) if (pdf_urls_a and pdf_urls_b) else False

    tokens_a = _all_tokens(title_a)
    tokens_b = _all_tokens(title_b)

    if same_notice_title or shared_pdfs:
        if tokens_a and tokens_b and (tokens_a <= tokens_b or tokens_b <= tokens_a):
            return True
        spec_a = _specific_tokens(title_a)
        spec_b = _specific_tokens(title_b)
        if spec_a and spec_b and (spec_a <= spec_b or spec_b <= spec_a):
            return True

    spec_title_a = _specific_tokens(title_a)
    spec_title_b = _specific_tokens(title_b)
    if len(spec_title_a & spec_title_b) >= 2:
        combined_a = _specific_tokens(f"{title_a} {desc_a or ''}")
        combined_b = _specific_tokens(f"{title_b} {desc_b or ''}")
        union = combined_a | combined_b
        if union and (len(combined_a & combined_b) / len(union)) >= 0.7:
            return True

    return False


class DeadlineRepository:
    """SQLite repository for storing, deduplicating, and querying deadlines."""

    def __init__(
        self,
        db_manager: Optional[DatabaseManager] = None,
        due_soon_days: Optional[int] = None,
    ) -> None:
        self.db = db_manager or DatabaseManager()
        self.db.initialize()
        self.due_soon_days = (
            due_soon_days if due_soon_days is not None else get_settings().deadline_due_soon_days
        )

    def is_notice_processed(self, notice_id: str, content_hash: str) -> bool:
        """Return True if this notice's current content_hash was already processed for deadlines."""
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT content_hash FROM notice_deadline_state
                WHERE notice_id = ?
                """,
                (notice_id,),
            ).fetchone()
            return row is not None and row["content_hash"] == content_hash

    def count_unprocessed_notices(self) -> int:
        """Return count of notices whose current content_hash lacks a deadline scan record."""
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM notices n
                LEFT JOIN notice_deadline_state s ON s.notice_id = n.id
                WHERE s.notice_id IS NULL OR s.content_hash != n.content_hash
                """
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def list_unprocessed_notices(self, limit: Optional[int] = None) -> list[NoticeRecord]:
        """Load persisted notices that have not yet been scanned at their current content_hash."""
        limit_sql = "LIMIT ?" if limit is not None else ""
        params: list[object] = [limit] if limit is not None else []
        notice_repo = NoticeRepository(self.db)
        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT n.*
                FROM notices n
                LEFT JOIN notice_deadline_state s ON s.notice_id = n.id
                WHERE s.notice_id IS NULL OR s.content_hash != n.content_hash
                ORDER BY (n.published_date IS NULL) ASC, n.published_date DESC
                {limit_sql}
                """,
                params,
            ).fetchall()
            ids = [row["id"] for row in rows]
            pdfs_map = notice_repo._load_pdfs_for_notices(conn, ids)
            return [notice_repo._row_to_notice(row, pdfs_map.get(row["id"], [])) for row in rows]

    def save_deadlines_for_notice(
        self,
        notice: NoticeRecord,
        deadlines: Sequence[ExtractedDeadline],
        processed_at: Optional[datetime] = None,
    ) -> int:
        """Replace deadlines for a notice, prevent cross-notice duplicates, and record hash."""
        now_iso = _to_iso(processed_at or datetime.now(timezone.utc))
        source_url = notice.source_url or notice.link or (notice.pdf_urls[0] if notice.pdf_urls else None)
        pdf_urls_json = json.dumps(notice.pdf_urls)

        unique_items: list[ExtractedDeadline] = []
        seen_keys: set[str] = set()
        for item in deadlines:
            dedupe_key = build_deadline_dedupe_key(item.due_date, item.title)
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)
            unique_items.append(item)

        saved_count = 0
        with self.db.connection() as conn:
            conn.execute("DELETE FROM deadlines WHERE notice_id = ?", (notice.id,))

            for item in unique_items:
                existing_same_day = conn.execute(
                    """
                    SELECT d.title, d.description, d.pdf_urls_json, n.title AS source_notice_title
                    FROM deadlines d
                    JOIN notices n ON n.id = d.notice_id
                    WHERE d.due_date = ? AND d.notice_id != ?
                    """,
                    (item.due_date.isoformat(), notice.id),
                ).fetchall()

                is_cross_dup = any(
                    are_cross_notice_duplicates(
                        title_a=item.title,
                        desc_a=item.description,
                        notice_title_a=notice.title,
                        pdf_urls_a=notice.pdf_urls,
                        title_b=row["title"],
                        desc_b=row["description"],
                        notice_title_b=row["source_notice_title"],
                        pdf_urls_b=json.loads(row["pdf_urls_json"]) if row["pdf_urls_json"] else [],
                    )
                    for row in existing_same_day
                )
                if is_cross_dup:
                    continue

                dedupe_key = build_deadline_dedupe_key(item.due_date, item.title)
                deadline_id = build_deadline_id(notice.id, item.due_date, item.title)
                cursor = conn.execute(
                    """
                    INSERT INTO deadlines (
                        id, notice_id, title, due_date, category, description,
                        source_url, pdf_urls_json, dedupe_key, extraction_source,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(dedupe_key) DO NOTHING
                    """,
                    (
                        deadline_id,
                        notice.id,
                        item.title.strip(),
                        item.due_date.isoformat(),
                        notice.category,
                        item.description,
                        source_url,
                        pdf_urls_json,
                        dedupe_key,
                        item.extraction_source,
                        now_iso,
                        now_iso,
                    ),
                )
                saved_count += cursor.rowcount

            conn.execute(
                """
                INSERT INTO notice_deadline_state (notice_id, content_hash, deadline_count, processed_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(notice_id) DO UPDATE SET
                    content_hash = excluded.content_hash,
                    deadline_count = excluded.deadline_count,
                    processed_at = excluded.processed_at
                """,
                (notice.id, notice.content_hash, saved_count, now_iso),
            )

        return saved_count

    def deduplicate_existing_deadlines(self) -> int:
        """Remove cross-notice duplicate deadlines while preserving the canonical source notice."""
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT d.id, d.notice_id, d.title, d.due_date, d.category, d.description,
                       d.pdf_urls_json, d.created_at,
                       n.title AS source_notice_title, n.published_date AS notice_published_date
                FROM deadlines d
                JOIN notices n ON n.id = d.notice_id
                ORDER BY
                    d.due_date ASC,
                    (LOWER(COALESCE(d.category, '')) = 'notifications') ASC,
                    (n.published_date IS NULL) ASC,
                    n.published_date ASC,
                    d.created_at ASC
                """
            ).fetchall()

            kept_by_date: dict[str, list[tuple[sqlite3.Row, list[str]]]] = {}
            duplicate_ids: list[str] = []

            for row in rows:
                due_iso = row["due_date"]
                pdf_urls = json.loads(row["pdf_urls_json"]) if row["pdf_urls_json"] else []
                candidates = kept_by_date.setdefault(due_iso, [])

                matched_dup = any(
                    row["notice_id"] != kept_row["notice_id"]
                    and are_cross_notice_duplicates(
                        title_a=row["title"],
                        desc_a=row["description"],
                        notice_title_a=row["source_notice_title"],
                        pdf_urls_a=pdf_urls,
                        title_b=kept_row["title"],
                        desc_b=kept_row["description"],
                        notice_title_b=kept_row["source_notice_title"],
                        pdf_urls_b=kept_pdfs,
                    )
                    for kept_row, kept_pdfs in candidates
                )
                if matched_dup:
                    duplicate_ids.append(row["id"])
                else:
                    candidates.append((row, pdf_urls))

            if duplicate_ids:
                placeholders = ",".join("?" for _ in duplicate_ids)
                conn.execute(
                    f"DELETE FROM deadlines WHERE id IN ({placeholders})",
                    duplicate_ids,
                )

            return len(duplicate_ids)

    def _build_filter_clause(
        self,
        category: Optional[str],
        status: Optional[DeadlineStatus],
        ref_today: date,
    ) -> tuple[str, list[object]]:
        clauses: list[str] = []
        params: list[object] = []

        resolved_categories = resolve_category_filter(category)
        if resolved_categories:
            placeholders = ", ".join("LOWER(?)" for _ in resolved_categories)
            clauses.append(f"LOWER(d.category) IN ({placeholders})")
            params.extend(resolved_categories)

        today_iso = ref_today.isoformat()
        cutoff_iso = (ref_today + timedelta(days=self.due_soon_days)).isoformat()

        if status == "Expired":
            clauses.append("d.due_date < ?")
            params.append(today_iso)
        elif status == "Due Soon":
            clauses.append("d.due_date >= ? AND d.due_date <= ?")
            params.extend([today_iso, cutoff_iso])
        elif status == "Upcoming":
            clauses.append("d.due_date > ?")
            params.append(cutoff_iso)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return where_sql, params

    def _row_to_item(self, row: sqlite3.Row, ref_today: date) -> DeadlineItem:
        due = date.fromisoformat(row["due_date"])
        status, days_remaining = compute_deadline_status(
            due_date=due,
            today=ref_today,
            due_soon_days=self.due_soon_days,
        )
        pdf_urls = json.loads(row["pdf_urls_json"]) if row["pdf_urls_json"] else []
        return DeadlineItem(
            id=row["id"],
            notice_id=row["notice_id"],
            title=row["title"],
            due_date=due,
            days_remaining=days_remaining,
            category=row["category"],
            status=status,
            description=row["description"],
            source_notice_title=row["source_notice_title"],
            source_url=row["source_url"],
            pdf_urls=pdf_urls,
            created_at=_from_iso(row["created_at"]),
            updated_at=_from_iso(row["updated_at"]),
        )

    def list_deadlines(
        self,
        category: Optional[str] = None,
        status: Optional[DeadlineStatus] = None,
        limit: Optional[int] = None,
        offset: int = 0,
        today: Optional[date] = None,
    ) -> tuple[list[DeadlineItem], int]:
        """List persisted deadlines with dynamic status, category/status filters, and pagination."""
        ref_today = today or datetime.now().date()
        today_iso = ref_today.isoformat()
        where_sql, params = self._build_filter_clause(
            category=category,
            status=status,
            ref_today=ref_today,
        )

        with self.db.connection() as conn:
            total_row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM deadlines d {where_sql}",
                params,
            ).fetchone()
            total = int(total_row["cnt"]) if total_row else 0

            query_params: list[object] = list(params)
            # Active deadlines first (soonest due date ascending), expired deadlines after (most recent first).
            order_sql = (
                "ORDER BY (d.due_date < ?) ASC, "
                "CASE WHEN d.due_date >= ? THEN d.due_date END ASC, "
                "d.due_date DESC, d.title ASC"
            )
            query_params.extend([today_iso, today_iso])

            limit_sql = ""
            if limit is not None:
                limit_sql = "LIMIT ? OFFSET ?"
                query_params.extend([limit, offset])

            rows = conn.execute(
                f"""
                SELECT d.*, n.title AS source_notice_title
                FROM deadlines d
                JOIN notices n ON n.id = d.notice_id
                {where_sql}
                {order_sql}
                {limit_sql}
                """,
                query_params,
            ).fetchall()

        items = [self._row_to_item(row, ref_today) for row in rows]
        return items, total
