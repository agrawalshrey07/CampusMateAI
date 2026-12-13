from app.core.config import Settings


class GeminiService:
    """Scaffold service for summarizing notices and answering questions via Gemini API."""

    def __init__(self, settings: Settings) -> None:
        self.model = settings.gemini_model
        self.is_configured = settings.is_gemini_configured
        # Keep the API key encapsulated; pass to the official SDK client when implemented.
        self._api_key = settings.gemini_api_key

    async def summarize_and_answer(self, query: str, context: str = "") -> str:
        """Generate an AI summary or answer grounded in notice context.

        Note: Live Gemini API integration will be implemented in a later milestone.
        """
        _ = (query, context)
        if not self.is_configured:
            return (
                "CampusMate AI backend is running, but GEMINI_API_KEY is not configured yet "
                "and live summarization is scheduled for the next development phase."
            )
        return (
            "CampusMate AI chat scaffold is ready. Live notice fetching, PDF reading, "
            "and Gemini summarization will be connected in the next phase."
        )
