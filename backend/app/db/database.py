from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator, Optional

from app.core.config import get_settings

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS notices (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    published_date TEXT,
    category TEXT,
    department TEXT,
    link TEXT UNIQUE,
    source_url TEXT,
    pdf_urls_json TEXT NOT NULL DEFAULT '[]',
    has_pdf INTEGER NOT NULL DEFAULT 0,
    extracted_pdf_text TEXT,
    pdf_extraction_status TEXT NOT NULL DEFAULT 'none',
    content_hash TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_synced_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_notices_published_date
    ON notices (published_date);

CREATE INDEX IF NOT EXISTS idx_notices_category
    ON notices (LOWER(category));

CREATE TABLE IF NOT EXISTS notice_pdfs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    notice_id TEXT NOT NULL,
    pdf_url TEXT NOT NULL,
    position INTEGER NOT NULL DEFAULT 0,
    extraction_status TEXT NOT NULL,
    extracted_text TEXT,
    page_count INTEGER NOT NULL DEFAULT 0,
    content_sha256 TEXT,
    etag TEXT,
    last_modified TEXT,
    last_checked_at TEXT,
    error TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (notice_id) REFERENCES notices(id) ON DELETE CASCADE,
    UNIQUE (notice_id, pdf_url)
);

CREATE INDEX IF NOT EXISTS idx_notice_pdfs_notice_id
    ON notice_pdfs (notice_id);

CREATE TABLE IF NOT EXISTS deadlines (
    id TEXT PRIMARY KEY,
    notice_id TEXT NOT NULL,
    title TEXT NOT NULL,
    due_date TEXT NOT NULL,
    category TEXT,
    description TEXT,
    source_url TEXT,
    pdf_urls_json TEXT NOT NULL DEFAULT '[]',
    dedupe_key TEXT NOT NULL UNIQUE,
    extraction_source TEXT NOT NULL DEFAULT 'rule',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (notice_id) REFERENCES notices(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_deadlines_due_date
    ON deadlines (due_date);

CREATE INDEX IF NOT EXISTS idx_deadlines_category
    ON deadlines (LOWER(category));

CREATE INDEX IF NOT EXISTS idx_deadlines_notice_id
    ON deadlines (notice_id);

CREATE TABLE IF NOT EXISTS notice_deadline_state (
    notice_id TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL,
    deadline_count INTEGER NOT NULL DEFAULT 0,
    processed_at TEXT NOT NULL,
    FOREIGN KEY (notice_id) REFERENCES notices(id) ON DELETE CASCADE
);
"""


class DatabaseManager:
    """Manages SQLite connections and schema initialization for CampusMate AI."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        resolved_path = Path(db_path) if db_path is not None else Path(get_settings().database_path)
        self.db_path = resolved_path

    def initialize(self) -> None:
        """Ensure the database directory exists and create tables/indexes if missing."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript(_SCHEMA_SQL)
            self._migrate_schema(conn)

    @staticmethod
    def _migrate_schema(conn: sqlite3.Connection) -> None:
        """Apply additive migrations for existing SQLite databases."""
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(notice_pdfs)").fetchall()
        }
        if "last_checked_at" not in cols:
            conn.execute("ALTER TABLE notice_pdfs ADD COLUMN last_checked_at TEXT;")
            conn.execute(
                """
                UPDATE notice_pdfs
                SET last_checked_at = updated_at
                WHERE extraction_status IN ('extracted', 'empty_or_scanned')
                  AND last_checked_at IS NULL
                """
            )

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured SQLite connection with transactional commit/rollback."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
