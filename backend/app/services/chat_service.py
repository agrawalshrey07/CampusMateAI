import logging

from app.db.notice_repository import NoticeRepository
from app.models.chat import ChatRequest, ChatResponse
from app.services.chat_context import build_chat_context
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.notice_sync import NoticeSyncService

logger = logging.getLogger(__name__)


class ChatService:
    """Orchestrates notice sync, context retrieval, and grounded Gemini chat responses."""

    def __init__(
        self,
        sync_service: NoticeSyncService,
        repository: NoticeRepository,
        gemini_service: GeminiService,
    ) -> None:
        self.sync_service = sync_service
        self.repository = repository
        self.gemini_service = gemini_service

    async def answer_query(
        self,
        payload: ChatRequest,
        sync_before_query: bool = True,
    ) -> ChatResponse:
        """Synchronize notices, retrieve grounded context, and query Gemini."""
        if sync_before_query:
            try:
                await self.sync_service.sync_notices()
            except Exception as exc:
                logger.warning("Notice sync failed before chat; falling back to SQLite records: %s", exc)

        records = self.repository.list_notices(
            start_date=payload.start_date,
            end_date=payload.end_date,
            category=payload.category,
        )

        if not records:
            return ChatResponse(
                status="no_notices",
                answer="No MITS Gwalior notices were found matching your selected filters.",
                sources=[],
                citations=[],
                matched_notices=0,
                gemini_configured=self.gemini_service.is_configured,
            )

        bundle = build_chat_context(records=records, query=payload.query)

        if not self.gemini_service.is_configured:
            return ChatResponse(
                status="unconfigured",
                answer=(
                    "CampusMate AI backend is running, but GEMINI_API_KEY is not configured yet. "
                    "Matching official notices from MITS Gwalior are listed below."
                ),
                sources=bundle.sources,
                citations=bundle.citations,
                matched_notices=len(bundle.citations),
                gemini_configured=False,
            )

        try:
            answer = await self.gemini_service.summarize_and_answer(
                query=payload.query,
                context=bundle.context_text,
            )
        except GeminiServiceError as exc:
            return ChatResponse(
                status="error",
                answer=(
                    f"Unable to generate an AI answer right now ({exc.message}). "
                    "You can still review the matching official notices listed below."
                ),
                sources=bundle.sources,
                citations=bundle.citations,
                matched_notices=len(bundle.citations),
                gemini_configured=self.gemini_service.is_configured,
            )

        return ChatResponse(
            status="ok",
            answer=answer,
            sources=bundle.sources,
            citations=bundle.citations,
            matched_notices=len(bundle.citations),
            gemini_configured=True,
        )
