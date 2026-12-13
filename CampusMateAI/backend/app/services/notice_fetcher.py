from datetime import date
from typing import Optional

from app.core.config import Settings
from app.models.notice import NoticeSummary


class NoticeFetcherService:
    """Scaffold service for fetching and date-filtering public college notices."""

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.college_notice_base_url
        self.timeout_seconds = settings.request_timeout_seconds

    async def fetch_notices(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> list[NoticeSummary]:
        """Fetch public college notices filtered by an optional date range.

        Note: Scraping and portal adapters will be implemented in a later milestone.
        """
        _ = (start_date, end_date)
        return []
