from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Sequence

from app.models.chat import NoticeCitation
from app.models.notice import NoticeRecord

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")

_STOPWORDS = frozenset(
    {
        "about",
        "ai",
        "all",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "by",
        "campusmate",
        "can",
        "circular",
        "circulars",
        "college",
        "could",
        "did",
        "do",
        "does",
        "find",
        "for",
        "from",
        "get",
        "give",
        "gwalior",
        "have",
        "how",
        "in",
        "info",
        "information",
        "is",
        "it",
        "latest",
        "list",
        "me",
        "mits",
        "my",
        "new",
        "not",
        "notice",
        "notices",
        "of",
        "on",
        "or",
        "our",
        "please",
        "recent",
        "regarding",
        "should",
        "show",
        "tell",
        "that",
        "the",
        "there",
        "this",
        "to",
        "update",
        "updates",
        "us",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "would",
        "you",
        "your",
    }
)


@dataclass(frozen=True)
class ChatContextBundle:
    """Ranked notices, formatted LLM context, and citations for a chat query."""

    context_text: str
    selected_records: list[NoticeRecord]
    citations: list[NoticeCitation]
    sources: list[str]
    used_fallback: bool = False


def _normalize_for_match(text: str) -> str:
    return text.lower().replace(".", "")


def extract_query_keywords(query: str) -> list[str]:
    """Extract deduplicated search keywords from a natural-language user query."""
    normalized = _normalize_for_match(query)
    seen: set[str] = set()
    keywords: list[str] = []
    for token in _TOKEN_RE.findall(normalized):
        if token in _STOPWORDS or token in seen:
            continue
        seen.add(token)
        keywords.append(token)
    return keywords


def score_notice_relevance(
    record: NoticeRecord,
    keywords: list[str],
) -> int:
    """Compute keyword relevance score across notice title, category, description, and PDF text."""
    if not keywords:
        return 0

    title = _normalize_for_match(record.title)
    category = _normalize_for_match(record.category or "")
    description = _normalize_for_match(record.description or "")
    pdf_text = _normalize_for_match(record.extracted_pdf_text or "")

    score = 0
    for kw in keywords:
        if kw in title:
            score += 6
        if kw in category:
            score += 4
        if kw in description:
            score += 3
        if kw in pdf_text:
            hits = min(pdf_text.count(kw), 4)
            score += 3 + hits

    if len(keywords) >= 2:
        phrase = " ".join(keywords)
        if phrase in title:
            score += 8
        elif phrase in description or phrase in pdf_text:
            score += 5

    return score


def _extract_relevant_excerpt(text: str, keywords: list[str], max_chars: int) -> str:
    if len(text) <= max_chars:
        return text

    lowered = _normalize_for_match(text)
    best_pos = -1
    for kw in keywords:
        pos = lowered.find(kw)
        if pos != -1 and (best_pos == -1 or pos < best_pos):
            best_pos = pos

    if best_pos <= max_chars // 3:
        return text[:max_chars].rstrip() + "..."

    start = max(0, best_pos - (max_chars // 4))
    end = min(len(text), start + max_chars)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""
    return f"{prefix}{text[start:end].strip()}{suffix}"


def format_source_label(record: NoticeRecord) -> str:
    """Format a human-readable citation string compatible with ChatResponse.sources."""
    date_part = (
        f" ({record.published_date.date().isoformat()})"
        if record.published_date is not None
        else ""
    )
    url = record.source_url or record.link or (record.pdf_urls[0] if record.pdf_urls else None)
    if url:
        return f"{record.title}{date_part} — {url}"
    return f"{record.title}{date_part}"


def build_chat_context(
    records: Sequence[NoticeRecord],
    query: str,
    max_notices: int = 6,
    max_chars_per_notice: int = 3000,
    max_total_chars: int = 16000,
) -> ChatContextBundle:
    """Rank persisted notices for a query and assemble a bounded Gemini prompt context."""
    if not records:
        return ChatContextBundle(
            context_text="",
            selected_records=[],
            citations=[],
            sources=[],
            used_fallback=False,
        )

    keywords = extract_query_keywords(query)
    scored = [
        (
            score_notice_relevance(record, keywords),
            record.published_date or datetime.min.replace(tzinfo=timezone.utc),
            idx,
            record,
        )
        for idx, record in enumerate(records)
    ]

    positive_matches = [item for item in scored if item[0] > 0]
    used_fallback = False

    if positive_matches:
        positive_matches.sort(key=lambda item: (item[0], item[1], -item[2]), reverse=True)
        selected = [item[3] for item in positive_matches[:max_notices]]
    else:
        used_fallback = True
        selected = list(records[: min(max_notices, 5)])

    blocks: list[str] = []
    included_records: list[NoticeRecord] = []
    total_chars = 0

    for idx, record in enumerate(selected, start=1):
        pub_str = (
            record.published_date.date().isoformat()
            if record.published_date is not None
            else "Unknown"
        )
        url = record.source_url or record.link or "N/A"
        pdfs_str = ", ".join(record.pdf_urls) if record.pdf_urls else "None"

        lines = [
            f"[Notice {idx}]",
            f"Title: {record.title}",
            f"Published Date: {pub_str}",
            f"Category: {record.category or 'General'}",
            f"Source URL: {url}",
            f"PDF URLs: {pdfs_str}",
        ]
        if record.description:
            lines.append(f"Description: {record.description[:800]}")
        if record.extracted_pdf_text:
            excerpt = _extract_relevant_excerpt(
                record.extracted_pdf_text,
                keywords=keywords,
                max_chars=max_chars_per_notice,
            )
            lines.append(f"Extracted PDF Text:\n{excerpt}")

        block = "\n".join(lines)
        if total_chars + len(block) > max_total_chars and included_records:
            break

        blocks.append(block)
        included_records.append(record)
        total_chars += len(block) + 2

    citations = [
        NoticeCitation(
            id=rec.id,
            title=rec.title,
            published_date=rec.published_date,
            category=rec.category,
            department=rec.department or rec.category,
            source_url=rec.source_url or rec.link or (rec.pdf_urls[0] if rec.pdf_urls else None),
            pdf_urls=list(rec.pdf_urls),
            has_pdf=bool(rec.has_pdf or rec.pdf_urls),
        )
        for rec in included_records
    ]
    sources = [format_source_label(rec) for rec in included_records]

    return ChatContextBundle(
        context_text="\n\n---\n\n".join(blocks),
        selected_records=included_records,
        citations=citations,
        sources=sources,
        used_fallback=used_fallback,
    )
