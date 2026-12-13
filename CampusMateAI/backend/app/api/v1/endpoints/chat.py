from fastapi import APIRouter, Depends, HTTPException

from app.api.v1.endpoints.notices import get_notice_repository, get_notice_sync_service
from app.core.config import Settings, get_settings
from app.db.notice_repository import NoticeRepository
from app.models.chat import ChatRequest, ChatResponse
from app.services.chat_service import ChatService
from app.services.gemini_service import GeminiService
from app.services.notice_sync import NoticeSyncService

router = APIRouter()


def get_gemini_service(
    settings: Settings = Depends(get_settings),
) -> GeminiService:
    """Provide a configured GeminiService instance."""
    return GeminiService(settings)


def get_chat_service(
    sync_service: NoticeSyncService = Depends(get_notice_sync_service),
    repository: NoticeRepository = Depends(get_notice_repository),
    gemini_service: GeminiService = Depends(get_gemini_service),
) -> ChatService:
    """Provide a configured ChatService instance."""
    return ChatService(
        sync_service=sync_service,
        repository=repository,
        gemini_service=gemini_service,
    )


@router.post("", response_model=ChatResponse, summary="Ask CampusMate AI")
async def chat_with_notices(
    payload: ChatRequest,
    chat_service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    """Answer student questions grounded in synchronized MITS notices and PDF text."""
    if payload.start_date is not None and payload.end_date is not None and payload.start_date > payload.end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date cannot be greater than end_date.",
        )

    return await chat_service.answer_query(payload)
