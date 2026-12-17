from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter()


@router.get("/health", summary="Service health check")
async def health_check(settings: Settings = Depends(get_settings)) -> dict:
    """Return service status and non-sensitive configuration readiness."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "gemini_configured": settings.is_gemini_configured,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
