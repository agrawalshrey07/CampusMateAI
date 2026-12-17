from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.gemini_service import GeminiService


def get_gemini_service(
    settings: Settings = Depends(get_settings),
) -> GeminiService:
    """Provide a configured GeminiService instance."""
    return GeminiService(settings)
