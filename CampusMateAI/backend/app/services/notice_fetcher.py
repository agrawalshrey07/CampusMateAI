import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import html
from html.parser import HTMLParser
import logging
import re
from typing import Optional, Sequence
from urllib.parse import urljoin, urlparse
import xml.etree.ElementTree as ET

import httpx

from app.core.config import Settings
from app.models.notice import NoticeSummary

logger = logging.getLogger(__name__)

_UNSAFE_XML_PATTERN = re.compile(r"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_CDATA_PATTERN = re.compile(r"<!\[CDATA\[.*?\]\]>", re.DOTALL)
_WHITESPACE_PATTERN = re.compile(r"\s+")


@dataclass(frozen=True)
class RSSFeedSource:
    """Configuration for a single MITS Gwalior notice RSS category feed."""

    category: str
    path: str


MITS_NOTICE_FEEDS: tuple[RSSFeedSource, ...] = (
    RSSFeedSource(category="Academic", path="/academic?format=feed&type=rss"),
    RSSFeedSource(category="Examination", path="/exam?format=feed&type=rss"),
    RSSFeedSource(category="Admission", path="/latest-admission?format=feed&type=rss"),
    RSSFeedSource(category="Scholarship", path="/all-scholarship?format=feed&type=rss"),
    RSSFeedSource(category="Events", path="/all-events?format=feed&type=rss"),
    RSSFeedSource(category="Tenders", path="/all-tenders?format=feed&type=rss"),
    RSSFeedSource(category="Recruitment", path="/recruitment?format=feed&type=rss"),
    RSSFeedSource(category="Notifications", path="/notifications?format=feed&type=rss"),
)


class _DescriptionHTMLParser(HTMLParser):
    """Extract clean plain text and PDF URLs from RSS description HTML."""

    _SKIP_TAGS = frozenset({"script", "style"})
    _PDF_ATTRS = (
        ("a", "href"),
        ("object", "data"),
        ("iframe", "src"),
        ("embed", "src"),
    )

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self._base_url = base_url
        self._skip_depth = 0
        self._text_parts: list[str] = []
        self._pdf_urls: list[str] = []
        self._seen_pdfs: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in self._SKIP_TAGS:
            self._skip_depth += 1
            return

        attr_map = {k.lower(): v for k, v in attrs if v}
        for target_tag, attr_name in self._PDF_ATTRS:
            if tag_lower == target_tag and attr_name in attr_map:
                self._record_pdf_if_applicable(attr_map[attr_name])

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._text_parts.append(data)

    def _record_pdf_if_applicable(self, raw_url: str) -> None:
        cleaned = raw_url.strip()
        if not cleaned:
            return
        resolved = urljoin(self._base_url, cleaned)
        parsed = urlparse(resolved)
        if parsed.path.lower().endswith(".pdf") and resolved not in self._seen_pdfs:
            self._seen_pdfs.add(resolved)
            self._pdf_urls.append(resolved)

    @property
    def text(self) -> Optional[str]:
        joined = _WHITESPACE_PATTERN.sub(" ", " ".join(self._text_parts)).strip()
        return joined or None

    @property
    def pdf_urls(self) -> list[str]:
        return list(self._pdf_urls)


def parse_pub_date(raw_date: Optional[str]) -> Optional[datetime]:
    """Parse an RSS publication date string into a timezone-aware UTC datetime.

    Returns None when the input is missing or cannot be parsed; never invents dates.
    """
    if not raw_date or not raw_date.strip():
        return None

    candidate = raw_date.strip()
    parsed: Optional[datetime] = None

    try:
        parsed = parsedate_to_datetime(candidate)
    except (TypeError, ValueError):
        parsed = None

    if parsed is None:
        try:
            iso_candidate = candidate.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(iso_candidate)
        except ValueError:
            return None

    if parsed.tzinfo is None:
        # Assume UTC when an offset is omitted so returned timestamps stay timezone-aware.
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def extract_description_and_pdfs(raw_html: Optional[str], base_url: str) -> tuple[Optional[str], list[str]]:
    """Extract cleaned text and resolved PDF URLs from an RSS item description."""
    if not raw_html or not raw_html.strip():
        return None, []

    parser = _DescriptionHTMLParser(base_url=base_url)
    parser.feed(html.unescape(raw_html))
    parser.close()
    return parser.text, parser.pdf_urls


def _normalize_url(raw_url: Optional[str], base_url: str) -> Optional[str]:
    if not raw_url or not raw_url.strip():
        return None
    resolved = urljoin(base_url, raw_url.strip())
    parsed = urlparse(resolved)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    normalized_path = parsed.path.rstrip("/") or "/"
    return parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        path=normalized_path,
    ).geturl()


def _build_notice_id(title: str, link: Optional[str], guid: Optional[str], category: str) -> str:
    seed = link or guid or f"{category}:{title}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def _get_child_text(element: ET.Element, tag_name: str) -> Optional[str]:
    child = element.find(tag_name)
    if child is None or child.text is None:
        return None
    text = child.text.strip()
    return text or None


def parse_rss_feed(xml_text: str, default_category: str, base_url: str) -> list[NoticeSummary]:
    """Safely parse an RSS 2.0 XML document into a list of NoticeSummary objects.

    Raises ValueError if the XML contains unsafe DTD/ENTITY declarations or is malformed.
    """
    if not xml_text or not xml_text.strip():
        raise ValueError("Empty RSS feed response.")

    xml_without_cdata = _CDATA_PATTERN.sub("", xml_text)
    if _UNSAFE_XML_PATTERN.search(xml_without_cdata):
        raise ValueError("Unsafe XML declaration (DOCTYPE/ENTITY) rejected.")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid RSS XML: {exc}") from exc

    channel = root.find("channel")
    if channel is None:
        raise ValueError("Invalid RSS XML: missing <channel> element.")

    notices: list[NoticeSummary] = []
    for item in channel.findall("item"):
        raw_title = _get_child_text(item, "title")
        if not raw_title:
            continue

        title = _WHITESPACE_PATTERN.sub(" ", html.unescape(raw_title)).strip()
        raw_link = _get_child_text(item, "link")
        raw_guid = _get_child_text(item, "guid")
        link = _normalize_url(raw_link, base_url) or _normalize_url(raw_guid, base_url)

        category = _get_child_text(item, "category") or default_category
        published_date = parse_pub_date(_get_child_text(item, "pubDate"))

        raw_description = _get_child_text(item, "description")
        description, pdf_urls = extract_description_and_pdfs(raw_description, base_url=base_url)

        notice_id = _build_notice_id(title=title, link=link, guid=raw_guid, category=category)
        notices.append(
            NoticeSummary(
                id=notice_id,
                title=title,
                published_date=published_date,
                category=category,
                department=category,
                link=link,
                source_url=link or (pdf_urls[0] if pdf_urls else None),
                description=description,
                pdf_urls=pdf_urls,
                has_pdf=bool(pdf_urls),
            )
        )

    return notices


def deduplicate_notices(notices: Sequence[NoticeSummary]) -> list[NoticeSummary]:
    """Remove duplicate notices across feeds while preserving order.

    Deduplicates by normalized link first, and secondarily by normalized
    (title, published_date) or (title, primary_pdf_url) for cross-posted items.
    """
    unique: list[NoticeSummary] = []
    seen_links: set[str] = set()
    seen_title_dates: set[tuple[str, datetime]] = set()
    seen_title_pdfs: set[tuple[str, str]] = set()

    for notice in notices:
        norm_link = notice.link.rstrip("/") if notice.link else None
        norm_title = notice.title.casefold().strip()
        title_date_key = (
            (norm_title, notice.published_date) if notice.published_date is not None else None
        )
        title_pdf_key = (norm_title, notice.pdf_urls[0]) if notice.pdf_urls else None

        if norm_link and norm_link in seen_links:
            continue
        if title_date_key is not None and title_date_key in seen_title_dates:
            continue
        if title_pdf_key is not None and title_pdf_key in seen_title_pdfs:
            continue

        if norm_link:
            seen_links.add(norm_link)
        if title_date_key is not None:
            seen_title_dates.add(title_date_key)
        if title_pdf_key is not None:
            seen_title_pdfs.add(title_pdf_key)

        unique.append(notice)

    return unique


def filter_notices_by_date(
    notices: Sequence[NoticeSummary],
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> list[NoticeSummary]:
    """Filter notices by inclusive start_date and end_date.

    Notices with published_date=None are excluded when any date bound is active.
    """
    if start_date is None and end_date is None:
        return list(notices)

    filtered: list[NoticeSummary] = []
    for notice in notices:
        if notice.published_date is None:
            continue
        notice_day = notice.published_date.date()
        if start_date is not None and notice_day < start_date:
            continue
        if end_date is not None and notice_day > end_date:
            continue
        filtered.append(notice)
    return filtered


class NoticeFetcherService:
    """Service for fetching, parsing, deduplicating, and filtering MITS Gwalior notices."""

    def __init__(
        self,
        settings: Settings,
        feeds: Sequence[RSSFeedSource] = MITS_NOTICE_FEEDS,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.base_url = settings.college_notice_base_url.rstrip("/") + "/"
        self.timeout_seconds = settings.request_timeout_seconds
        self.feeds = tuple(feeds)
        self._client = client

    async def _fetch_feed(self, client: httpx.AsyncClient, feed: RSSFeedSource) -> list[NoticeSummary]:
        feed_url = urljoin(self.base_url, feed.path.lstrip("/"))
        try:
            response = await client.get(feed_url)
            response.raise_for_status()
            return parse_rss_feed(
                xml_text=response.text,
                default_category=feed.category,
                base_url=self.base_url,
            )
        except httpx.HTTPError as exc:
            logger.warning("Network/HTTP error fetching RSS feed %s (%s): %s", feed.category, feed_url, exc)
            return []
        except ValueError as exc:
            logger.warning("Invalid RSS payload from %s (%s): %s", feed.category, feed_url, exc)
            return []

    async def fetch_notices(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
    ) -> list[NoticeSummary]:
        """Fetch notices from MITS Gwalior RSS feeds with optional date and category filtering."""
        target_feeds = self.feeds
        if category:
            target_category = category.strip().casefold()
            target_feeds = tuple(f for f in self.feeds if f.category.casefold() == target_category)
            if not target_feeds:
                return []

        if self._client is not None:
            results = await asyncio.gather(*(self._fetch_feed(self._client, feed) for feed in target_feeds))
        else:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                follow_redirects=True,
                headers={"User-Agent": "CampusMateAI/0.1 (+https://web.mitsgwalior.in/)"},
            ) as client:
                results = await asyncio.gather(*(self._fetch_feed(client, feed) for feed in target_feeds))

        combined = [notice for feed_items in results for notice in feed_items]
        unique = deduplicate_notices(combined)
        filtered = filter_notices_by_date(unique, start_date=start_date, end_date=end_date)

        # Sort newest notices first, placing undated notices at the end.
        filtered.sort(
            key=lambda n: (n.published_date is not None, n.published_date or datetime.min.replace(tzinfo=timezone.utc)),
            reverse=True,
        )
        return filtered
