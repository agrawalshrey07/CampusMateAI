from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.models.chat import ChatRequest, ChatResponse
from app.services.gemini_service import GeminiService

router = APIRouter()


@router.post("", response_model=ChatResponse, summary="Ask CampusMate AI (scaffold)")
async def chat_with_notices(
    payload: ChatRequest,
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    """Handle chat request using the scaffolded Gemini service."""
    service = GeminiService(settings)
    answer = await service.summarize_and_answer(query=payload.query)
    return ChatResponse(
        status="scaffold",
        answer=answer,
        sources=[],
        gemini_configured=settings.is_gemini_configured,
    )
