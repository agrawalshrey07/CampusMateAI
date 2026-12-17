from dataclasses import dataclass
from datetime import date
import json
import logging
import re
from typing import Optional

from app.models.deadline import ExtractedDeadline
from app.models.notice import NoticeRecord
from app.services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)

_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_DMY_RE = re.compile(r"\b(0?[1-9]|[12]\d|3[01])[./-](0?[1-9]|1[0-2])[./-](20\d{2})\b")
_YMD_RE = re.compile(r"\b(20\d{2})-(0?[1-9]|1[0-2])-(0?[1-9]|[12]\d|3[01])\b")
_D_MONTH_Y_RE = re.compile(
    r"\b(0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\s+(?:of\s+)?([A-Za-z]{3,9})\.?,?\s+(20\d{2})\b",
    re.IGNORECASE,
)
_MONTH_D_Y_RE = re.compile(
    r"\b([A-Za-z]{3,9})\.?\s+(0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?,?\s+(20\d{2})\b",
    re.IGNORECASE,
)

_ISSUE_PREFIX_RE = re.compile(
    r"(?:dated|date\s*:|dt\.?|published\s+on|issued\s+on|notice\s+no\.?\s*[\w/-]+\s*,?\s*dated)\s*$",
    re.IGNORECASE,
)

_POSITIVE_DEADLINE_CUE_RE = re.compile(
    r"\b(?:"
    r"last\s+date|hard\s+deadline|deadline|due\s+date|closing\s+date|last\s+day|"
    r"without\s+late\s+fee|with\s+late\s+fee|on\s+or\s+before|latest\s+by|"
    r"not\s+later\s+than|no\s+later\s+than|extended\s+(?:up\s*to|upto|till|to)|"
    r"apply\s+(?:on\s+or\s+)?(?:before|by|till)|submit(?:ted)?\s+(?:on\s+or\s+)?(?:before|by|till)|"
    r"submission\s+(?:last\s+date|deadline|date|by|before|till|upto)|"
    r"pay(?:ment)?\s+(?:on\s+or\s+)?(?:before|by|till|within)|"
    r"closed\s+on|closes\s+on"
    r")\b|अंतिम\s*तिथि|अन्तिम\s*तिथि",
    re.IGNORECASE,
)

_NON_DEADLINE_CONTEXT_RE = re.compile(
    r"\b(?:"
    r"time\s*table|timetable|major\s+evaluation|exam(?:ination)?\s+scheduled\s+on|"
    r"date\s+of\s+exam(?:ination)?|ufm\s+(?:meeting|notice)|"
    r"will\s+be\s+held\s+(?:on|from)|to\s+be\s+held\s+(?:on|from)|"
    r"organized\s+on|organised\s+on|schedule\s+of\s+interview|walk-?in\s+interview|"
    r"workshop\s+on|conference\s+on|fdp\s+on"
    r")\b",
    re.IGNORECASE,
)

_DEADLINE_SYSTEM_INSTRUCTION = (
    "You extract ONLY genuine submission, application, registration, fee payment, "
    "or tender/quotation deadlines from official MITS Gwalior college notices.\n"
    "Strict rules:\n"
    "1. Extract ONLY actionable deadlines (last date to apply, submit forms, pay fees, "
    "deposit documents, submit quotations/tenders, submit papers).\n"
    "2. DO NOT extract notice publication/issue dates (e.g., 'Dated 09.12.2026', 'Date: 18/11/2026').\n"
    "3. DO NOT extract examination timetable dates, interview dates, workshop/FDP/conference dates, "
    "or academic session ranges.\n"
    "4. Never invent or guess any date. Only return dates explicitly present in the notice text.\n"
    "5. Respond strictly with a JSON array of objects (or [] if no submission deadline exists). "
    "Each object must have keys: "
    '"title" (concise specific deadline name), '
    '"due_date" ("YYYY-MM-DD"), '
    '"description" (short 1-sentence action summary), '
    '"evidence_quote" (exact short phrase from the notice containing the deadline).'
)


@dataclass(frozen=True)
class DateOccurrence:
    """An explicit calendar date found at a specific character span in notice text."""

    parsed_date: date
    start: int
    end: int
    matched_text: str
    line: str
    is_issue_date: bool
    has_deadline_cue: bool
    is_non_deadline_context: bool


def _line_around(text: str, start: int, end: int) -> str:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    return " ".join(text[line_start:line_end].split())


def _local_window(text: str, start: int, end: int, radius: int = 130) -> str:
    win_start = max(0, start - radius)
    win_end = min(len(text), end + radius)
    return " ".join(text[win_start:win_end].split())


def extract_dates_with_context(text: str) -> list[DateOccurrence]:
    """Find all explicit calendar dates in text and classify their surrounding context."""
    raw_matches: list[tuple[int, int, date, str]] = []

    for m in _DMY_RE.finditer(text):
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            raw_matches.append((m.start(), m.end(), date(year, month, day), m.group(0)))
        except ValueError:
            continue

    for m in _YMD_RE.finditer(text):
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            raw_matches.append((m.start(), m.end(), date(year, month, day), m.group(0)))
        except ValueError:
            continue

    for m in _D_MONTH_Y_RE.finditer(text):
        day, month_str, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        month = _MONTHS.get(month_str)
        if month is not None:
            try:
                raw_matches.append((m.start(), m.end(), date(year, month, day), m.group(0)))
            except ValueError:
                continue

    for m in _MONTH_D_Y_RE.finditer(text):
        month_str, day, year = m.group(1).lower(), int(m.group(2)), int(m.group(3))
        month = _MONTHS.get(month_str)
        if month is not None:
            try:
                raw_matches.append((m.start(), m.end(), date(year, month, day), m.group(0)))
            except ValueError:
                continue

    # Deduplicate overlapping regex spans keeping earliest/longest.
    raw_matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    occurrences: list[DateOccurrence] = []
    last_end = -1
    for start, end, parsed_dt, matched_text in raw_matches:
        if start < last_end:
            continue
        last_end = end

        prefix = text[max(0, start - 60) : start]
        line = _line_around(text, start, end)
        window = _local_window(text, start, end)

        is_issue = bool(_ISSUE_PREFIX_RE.search(prefix))
        has_cue = bool(_POSITIVE_DEADLINE_CUE_RE.search(window))
        is_non_deadline = bool(_NON_DEADLINE_CONTEXT_RE.search(line)) and not has_cue

        occurrences.append(
            DateOccurrence(
                parsed_date=parsed_dt,
                start=start,
                end=end,
                matched_text=matched_text,
                line=line,
                is_issue_date=is_issue,
                has_deadline_cue=has_cue,
                is_non_deadline_context=is_non_deadline,
            )
        )

    return occurrences


def _build_notice_source_text(notice: NoticeRecord) -> str:
    parts = [f"Title: {notice.title}"]
    if notice.description:
        parts.append(f"Description: {notice.description}")
    if notice.extracted_pdf_text:
        parts.append(f"PDF Text:\n{notice.extracted_pdf_text}")
    return "\n\n".join(parts)


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _is_valid_date_for_deadline(
    candidate_date: date,
    occurrences_by_date: dict[date, list[DateOccurrence]],
    notice: NoticeRecord,
    evidence_quote: str = "",
) -> bool:
    """Validate that a candidate due_date genuinely exists in notice text as a deadline."""
    occs = occurrences_by_date.get(candidate_date)
    if not occs:
        return False

    # Reject if every occurrence of this date in the text is an issue/publication date or exam/event date.
    actionable_occs = [
        occ
        for occ in occs
        if not occ.is_issue_date and not occ.is_non_deadline_context
    ]
    if not actionable_occs:
        return False

    # Must have at least one occurrence near a submission/deadline cue.
    cued_occs = [occ for occ in actionable_occs if occ.has_deadline_cue]
    if not cued_occs:
        return False

    # Never confuse the RSS publication date with a deadline unless explicitly cued as a deadline.
    if notice.published_date is not None and candidate_date == notice.published_date.date():
        if not any(occ.has_deadline_cue and not occ.is_issue_date for occ in occs):
            return False

    if evidence_quote.strip():
        quote_lower = " ".join(evidence_quote.lower().split())
        if re.search(r"\b(?:dated|date\s*:|published\s+on|issued\s+on)\b", quote_lower) and not _POSITIVE_DEADLINE_CUE_RE.search(quote_lower):
            return False
        if _NON_DEADLINE_CONTEXT_RE.search(quote_lower) and not _POSITIVE_DEADLINE_CUE_RE.search(quote_lower):
            return False

    return True


def _extract_rule_based_deadlines(
    notice: NoticeRecord,
    occurrences: list[DateOccurrence],
) -> list[ExtractedDeadline]:
    """Extract deterministic submission deadlines directly from cued text occurrences."""
    results: list[ExtractedDeadline] = []
    seen_dates: set[date] = set()

    for occ in occurrences:
        if occ.is_issue_date or occ.is_non_deadline_context or not occ.has_deadline_cue:
            continue
        if notice.published_date is not None and occ.parsed_date == notice.published_date.date():
            # Already checked occ.has_deadline_cue and not occ.is_issue_date above,
            # but keep guard explicit if same day appears in header.
            pass
        if occ.parsed_date in seen_dates:
            continue
        seen_dates.add(occ.parsed_date)

        title = notice.title.strip()[:250]
        description = occ.line[:400] if occ.line else notice.description
        results.append(
            ExtractedDeadline(
                title=title,
                due_date=occ.parsed_date,
                description=description,
                extraction_source="rule",
            )
        )

    return results


class DeadlineExtractorService:
    """Extracts and text-validates submission deadlines from MITS notices and PDFs."""

    def __init__(self, gemini_service: Optional[GeminiService] = None) -> None:
        self.gemini_service = gemini_service

    async def extract_deadlines(self, notice: NoticeRecord) -> list[ExtractedDeadline]:
        """Extract genuine submission deadlines grounded in the notice and PDF text."""
        full_text = _build_notice_source_text(notice)
        occurrences = extract_dates_with_context(full_text)
        if not occurrences:
            return []

        has_actionable_signal = any(
            occ.has_deadline_cue and not occ.is_issue_date and not occ.is_non_deadline_context
            for occ in occurrences
        )
        if not has_actionable_signal:
            return []

        occurrences_by_date: dict[date, list[DateOccurrence]] = {}
        for occ in occurrences:
            occurrences_by_date.setdefault(occ.parsed_date, []).append(occ)

        if self.gemini_service is not None and self.gemini_service.is_configured:
            gemini_results = await self._extract_with_gemini(
                notice=notice,
                full_text=full_text,
                occurrences_by_date=occurrences_by_date,
            )
            if gemini_results is not None:
                return gemini_results

        return _extract_rule_based_deadlines(notice=notice, occurrences=occurrences)

    async def _extract_with_gemini(
        self,
        notice: NoticeRecord,
        full_text: str,
        occurrences_by_date: dict[date, list[DateOccurrence]],
    ) -> Optional[list[ExtractedDeadline]]:
        """Call Gemini for deadline extraction and validate every date against original text.

        Returns None on Gemini/JSON failure so the caller can fall back to rule extraction.
        """
        assert self.gemini_service is not None
        pub_str = (
            notice.published_date.date().isoformat()
            if notice.published_date is not None
            else "Unknown"
        )
        prompt = (
            f"Category: {notice.category or 'General'}\n"
            f"Notice Publication Date (DO NOT treat as a deadline): {pub_str}\n"
            f"{full_text[:12000]}"
        )

        try:
            raw_reply = await self.gemini_service.generate_from_prompt(
                system_instruction=_DEADLINE_SYSTEM_INSTRUCTION,
                user_prompt=prompt,
                temperature=0.0,
            )
        except GeminiServiceError as exc:
            logger.warning(
                "Gemini deadline extraction failed for notice %s (%s); falling back to rule extractor.",
                notice.id,
                exc.reason,
            )
            return None

        try:
            parsed = json.loads(_strip_json_fences(raw_reply))
        except ValueError:
            logger.warning("Gemini deadline extractor returned non-JSON for notice %s.", notice.id)
            return None

        if not isinstance(parsed, list):
            return None

        validated: list[ExtractedDeadline] = []
        seen_keys: set[tuple[date, str]] = set()

        for entry in parsed:
            if not isinstance(entry, dict):
                continue
            raw_due = entry.get("due_date")
            raw_title = entry.get("title")
            if not isinstance(raw_due, str) or not isinstance(raw_title, str):
                continue
            try:
                due_dt = date.fromisoformat(raw_due.strip())
            except ValueError:
                continue

            evidence = str(entry.get("evidence_quote") or "")
            if not _is_valid_date_for_deadline(
                candidate_date=due_dt,
                occurrences_by_date=occurrences_by_date,
                notice=notice,
                evidence_quote=evidence,
            ):
                logger.info(
                    "Rejected unverified Gemini deadline date %s for notice %s.",
                    due_dt.isoformat(),
                    notice.id,
                )
                continue

            clean_title = " ".join(raw_title.split())[:300]
            if not clean_title:
                continue

            key = (due_dt, clean_title.casefold())
            if key in seen_keys:
                continue
            seen_keys.add(key)

            raw_desc = entry.get("description")
            clean_desc = " ".join(str(raw_desc).split())[:500] if raw_desc else None

            validated.append(
                ExtractedDeadline(
                    title=clean_title,
                    due_date=due_dt,
                    description=clean_desc,
                    extraction_source="gemini",
                )
            )

        return validated
