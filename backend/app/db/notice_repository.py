from datetime import date, datetime, timezone
import json
import sqlite3
from typing import Optional

from app.db.database import DatabaseManager
from app.models.notice import NoticeRecord
from app.models.pdf import PDFDocumentResult


def _to_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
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


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


_CATEGORY_ALIASES: dict[str, tuple[str, ...]] = {
    "academics": ("Academic", "Academics"),
    "admission": ("Admission", "Admission Notification"),
    "admission notification": ("Admission Notification", "Admission"),
    "general": (
        "General",
        "Notifications",
        "Scholarship",
        "Tenders",
        "Recruitment",
        "Admission Notification",
        "Admission",
    ),
}

_UNFILTERED_CATEGORIES = frozenset({"all", "all notices"})


def resolve_category_filter(category: Optional[str]) -> Optional[tuple[str, ...]]:
    """Map frontend/user category labels to canonical MITS RSS category names."""
    if not category or not category.strip():
        return None
    cleaned = category.strip()
    lowered = cleaned.lower()
    if lowered in _UNFILTERED_CATEGORIES:
        return None
    if lowered in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[lowered]
    return (cleaned,)


class NoticeRepository:
    """SQLite repository for storing, updating, retrieving, and searching notices."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None) -> None:
        self.db = db_manager or DatabaseManager()
        self.db.initialize()

    @staticmethod
    def _row_to_pdf(row: sqlite3.Row) -> PDFDocumentResult:
        return PDFDocumentResult(
            url=row["pdf_url"],
            status=row["extraction_status"],
            text=row["extracted_text"],
            page_count=int(row["page_count"]),
            cached=False,
            content_sha256=row["content_sha256"],
            etag=row["etag"],
            last_modified=row["last_modified"],
            last_checked_at=_from_iso(row["last_checked_at"]),
            error=row["error"],
        )

    @staticmethod
    def _row_to_notice(row: sqlite3.Row, pdfs: list[PDFDocumentResult]) -> NoticeRecord:
        pdf_urls = json.loads(row["pdf_urls_json"]) if row["pdf_urls_json"] else []
        return NoticeRecord(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            published_date=_from_iso(row["published_date"]),
            category=row["category"],
            department=row["department"],
            link=row["link"],
            source_url=row["source_url"],
            pdf_urls=pdf_urls,
            has_pdf=bool(row["has_pdf"]),
            extracted_pdf_text=row["extracted_pdf_text"],
            pdf_extraction_status=row["pdf_extraction_status"],
            pdfs=pdfs,
            content_hash=row["content_hash"],
            created_at=_from_iso(row["created_at"]),
            updated_at=_from_iso(row["updated_at"]),
            last_synced_at=_from_iso(row["last_synced_at"]),
        )

    def _load_pdfs_for_notices(
        self,
        conn: sqlite3.Connection,
        notice_ids: list[str],
    ) -> dict[str, list[PDFDocumentResult]]:
        if not notice_ids:
            return {}
        placeholders = ",".join("?" for _ in notice_ids)
        rows = conn.execute(
            f"""
            SELECT * FROM notice_pdfs
            WHERE notice_id IN ({placeholders})
            ORDER BY position ASC, id ASC
            """,
            notice_ids,
        ).fetchall()
        grouped: dict[str, list[PDFDocumentResult]] = {nid: [] for nid in notice_ids}
        for row in rows:
            grouped.setdefault(row["notice_id"], []).append(self._row_to_pdf(row))
        return grouped

    def _replace_notice_pdfs(
        self,
        conn: sqlite3.Connection,
        notice_id: str,
        pdfs: list[PDFDocumentResult],
        timestamp_iso: str,
    ) -> None:
        conn.execute("DELETE FROM notice_pdfs WHERE notice_id = ?", (notice_id,))
        for idx, pdf in enumerate(pdfs):
            conn.execute(
                """
                INSERT INTO notice_pdfs (
                    notice_id, pdf_url, position, extraction_status,
                    extracted_text, page_count, content_sha256,
                    etag, last_modified, last_checked_at, error, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    notice_id,
                    pdf.url,
                    idx,
                    pdf.status,
                    pdf.text,
                    pdf.page_count,
                    pdf.content_sha256,
                    pdf.etag,
                    pdf.last_modified,
                    _to_iso(pdf.last_checked_at),
                    pdf.error,
                    timestamp_iso,
                ),
            )

    def insert_notice(self, notice: NoticeRecord) -> NoticeRecord:
        """Insert a new notice and its PDF extraction records."""
        now_iso = _to_iso(datetime.now(timezone.utc))
        created_iso = _to_iso(notice.created_at) or now_iso
        updated_iso = _to_iso(notice.updated_at) or now_iso
        synced_iso = _to_iso(notice.last_synced_at) or now_iso

        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO notices (
                    id, title, description, published_date, category, department,
                    link, source_url, pdf_urls_json, has_pdf,
                    extracted_pdf_text, pdf_extraction_status, content_hash,
                    created_at, updated_at, last_synced_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    notice.id,
                    notice.title,
                    notice.description,
                    _to_iso(notice.published_date),
                    notice.category,
                    notice.department or notice.category,
                    notice.link,
                    notice.source_url,
                    json.dumps(notice.pdf_urls),
                    int(notice.has_pdf),
                    notice.extracted_pdf_text,
                    notice.pdf_extraction_status,
                    notice.content_hash,
                    created_iso,
                    updated_iso,
                    synced_iso,
                ),
            )
            self._replace_notice_pdfs(conn, notice.id, notice.pdfs, updated_iso)

        saved = self.get_notice_by_id(notice.id)
        if saved is None:  # pragma: no cover - defensive guard
            raise RuntimeError(f"Inserted notice {notice.id} could not be retrieved.")
        return saved

    def update_notice(self, notice: NoticeRecord) -> NoticeRecord:
        """Update an existing notice's metadata and PDF extraction records."""
        now_iso = _to_iso(datetime.now(timezone.utc))
        updated_iso = _to_iso(notice.updated_at) or now_iso
        synced_iso = _to_iso(notice.last_synced_at) or now_iso

        with self.db.connection() as conn:
            cursor = conn.execute(
                """
                UPDATE notices
                SET title = ?,
                    description = ?,
                    published_date = ?,
                    category = ?,
                    department = ?,
                    link = ?,
                    source_url = ?,
                    pdf_urls_json = ?,
                    has_pdf = ?,
                    extracted_pdf_text = ?,
                    pdf_extraction_status = ?,
                    content_hash = ?,
                    updated_at = ?,
                    last_synced_at = ?
                WHERE id = ?
                """,
                (
                    notice.title,
                    notice.description,
                    _to_iso(notice.published_date),
                    notice.category,
                    notice.department or notice.category,
                    notice.link,
                    notice.source_url,
                    json.dumps(notice.pdf_urls),
                    int(notice.has_pdf),
                    notice.extracted_pdf_text,
                    notice.pdf_extraction_status,
                    notice.content_hash,
                    updated_iso,
                    synced_iso,
                    notice.id,
                ),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Notice '{notice.id}' does not exist.")
            self._replace_notice_pdfs(conn, notice.id, notice.pdfs, updated_iso)

        saved = self.get_notice_by_id(notice.id)
        if saved is None:  # pragma: no cover - defensive guard
            raise RuntimeError(f"Updated notice {notice.id} could not be retrieved.")
        return saved

    def touch_last_synced(self, notice_id: str, synced_at: Optional[datetime] = None) -> None:
        """Update only last_synced_at for an unchanged notice."""
        synced_iso = _to_iso(synced_at or datetime.now(timezone.utc))
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE notices SET last_synced_at = ? WHERE id = ?",
                (synced_iso, notice_id),
            )

    def update_pdf_check_metadata(
        self,
        notice_id: str,
        pdf_url: str,
        last_checked_at: datetime,
        etag: Optional[str] = None,
        last_modified: Optional[str] = None,
    ) -> None:
        """Update revalidation timestamp and HTTP validators for a persisted PDF."""
        checked_iso = _to_iso(last_checked_at)
        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE notice_pdfs
                SET last_checked_at = ?,
                    etag = COALESCE(?, etag),
                    last_modified = COALESCE(?, last_modified)
                WHERE notice_id = ? AND pdf_url = ?
                """,
                (checked_iso, etag, last_modified, notice_id, pdf_url),
            )

    def get_notice_by_id(self, notice_id: str) -> Optional[NoticeRecord]:
        """Retrieve a single notice and its PDFs by notice ID."""
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM notices WHERE id = ?", (notice_id,)).fetchone()
            if row is None:
                return None
            pdfs_map = self._load_pdfs_for_notices(conn, [notice_id])
            return self._row_to_notice(row, pdfs_map.get(notice_id, []))

    def get_notice_by_link(self, link: str) -> Optional[NoticeRecord]:
        """Retrieve a single notice by its canonical link URL."""
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM notices WHERE link = ?", (link,)).fetchone()
            if row is None:
                return None
            pdfs_map = self._load_pdfs_for_notices(conn, [row["id"]])
            return self._row_to_notice(row, pdfs_map.get(row["id"], []))

    def get_notice_by_title_and_date(
        self,
        title: str,
        published_date: Optional[datetime],
    ) -> Optional[NoticeRecord]:
        """Find an existing notice matching normalized title and publication timestamp."""
        if published_date is None:
            return None
        iso_date = _to_iso(published_date)
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT * FROM notices
                WHERE LOWER(TRIM(title)) = LOWER(TRIM(?))
                  AND published_date = ?
                LIMIT 1
                """,
                (title, iso_date),
            ).fetchone()
            if row is None:
                return None
            pdfs_map = self._load_pdfs_for_notices(conn, [row["id"]])
            return self._row_to_notice(row, pdfs_map.get(row["id"], []))

    def _build_filter_clause(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> tuple[str, list[object]]:
        clauses: list[str] = []
        params: list[object] = []

        if start_date is not None or end_date is not None:
            clauses.append("published_date IS NOT NULL")
        if start_date is not None:
            clauses.append("substr(published_date, 1, 10) >= ?")
            params.append(start_date.isoformat())
        if end_date is not None:
            clauses.append("substr(published_date, 1, 10) <= ?")
            params.append(end_date.isoformat())
        resolved_categories = resolve_category_filter(category)
        if resolved_categories:
            placeholders = ", ".join("LOWER(?)" for _ in resolved_categories)
            clauses.append(f"LOWER(category) IN ({placeholders})")
            params.extend(resolved_categories)
        if search_query and search_query.strip():
            pattern = f"%{_escape_like(search_query.strip().lower())}%"
            clauses.append(
                "("
                "LOWER(title) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(description, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(extracted_pdf_text, '')) LIKE ? ESCAPE '\\'"
                ")"
            )
            params.extend([pattern, pattern, pattern])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return where_sql, params

    def list_notices(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[NoticeRecord]:
        """Retrieve notices filtered by optional date range and category, newest first."""
        where_sql, params = self._build_filter_clause(
            start_date=start_date,
            end_date=end_date,
            category=category,
        )
        limit_sql = ""
        if limit is not None:
            limit_sql = "LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM notices
                {where_sql}
                ORDER BY (published_date IS NULL) ASC, published_date DESC, created_at DESC
                {limit_sql}
                """,
                params,
            ).fetchall()
            ids = [row["id"] for row in rows]
            pdfs_map = self._load_pdfs_for_notices(conn, ids)
            return [self._row_to_notice(row, pdfs_map.get(row["id"], [])) for row in rows]

    def search_notices(
        self,
        query: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        limit: Optional[int] = 50,
        offset: int = 0,
    ) -> list[NoticeRecord]:
        """Search notices by keyword across title, description, and extracted PDF text."""
        if not query or not query.strip():
            return self.list_notices(
                start_date=start_date,
                end_date=end_date,
                category=category,
                limit=limit,
                offset=offset,
            )

        where_sql, params = self._build_filter_clause(
            start_date=start_date,
            end_date=end_date,
            category=category,
            search_query=query,
        )
        limit_sql = ""
        if limit is not None:
            limit_sql = "LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM notices
                {where_sql}
                ORDER BY (published_date IS NULL) ASC, published_date DESC, created_at DESC
                {limit_sql}
                """,
                params,
            ).fetchall()
            ids = [row["id"] for row in rows]
            pdfs_map = self._load_pdfs_for_notices(conn, ids)
            return [self._row_to_notice(row, pdfs_map.get(row["id"], [])) for row in rows]

    def count_filtered_notices(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> int:
        """Return total number of persisted notices matching the active filters."""
        where_sql, params = self._build_filter_clause(
            start_date=start_date,
            end_date=end_date,
            category=category,
            search_query=search_query,
        )
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM notices {where_sql}",
                params,
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def count_notices(self) -> int:
        """Return total number of persisted notices."""
        with self.db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM notices").fetchone()
            return int(row["cnt"]) if row else 0
