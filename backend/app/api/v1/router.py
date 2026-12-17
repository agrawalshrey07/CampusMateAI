from fastapi import APIRouter

from app.api.v1.endpoints import chat, deadlines, health, notices

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(notices.router, prefix="/notices", tags=["Notices"])
api_router.include_router(deadlines.router, prefix="/deadlines", tags=["Deadlines"])
api_router.include_router(chat.router, prefix="/chat", tags=["Chat"])
