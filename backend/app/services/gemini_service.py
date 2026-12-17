import logging
from typing import Optional

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

_GROUNDING_SYSTEM_INSTRUCTION = (
    "You are CampusMate AI, an academic and administrative notice assistant for "
    "Madhav Institute of Technology and Science (MITS), Gwalior.\n"
    "Rules:\n"
    "1. Answer ONLY using the provided MITS Gwalior notices and extracted PDF text.\n"
    "2. Never invent dates, deadlines, fee amounts, exam rules, or URLs.\n"
    "3. If the provided notices do not contain enough information to answer the question, "
    "state that clearly and do not guess.\n"
    "4. Reference the relevant notice title(s), publication date(s), and source URL(s) in your answer.\n"
    "5. Keep the answer concise, accurate, and easy for students to act on."
)


class GeminiServiceError(Exception):
    """Raised when a Gemini API request fails or cannot be completed."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message


class GeminiService:
    """Service for summarizing notices and answering questions via the Gemini API."""

    def __init__(
        self,
        settings: Settings,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.model = settings.gemini_model
        self.is_configured = settings.is_gemini_configured
        self.timeout_seconds = settings.request_timeout_seconds
        # Keep the API key encapsulated; never log or expose it.
        self._api_key = settings.gemini_api_key.strip()
        self._client = client

    def _build_user_prompt(self, query: str, context: str) -> str:
        if context.strip():
            return (
                f"Official MITS Gwalior Notices Context:\n{context}\n\n"
                f"Student Question:\n{query.strip()}"
            )
        return (
            "No MITS Gwalior notice context was provided.\n\n"
            f"Student Question:\n{query.strip()}"
        )

    @staticmethod
    def _extract_response_text(payload: dict) -> str:
        candidates = payload.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise GeminiServiceError("empty_response", "Gemini returned no answer candidates.")

        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        texts = [
            part.get("text", "").strip()
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str) and part.get("text", "").strip()
        ]
        if not texts:
            raise GeminiServiceError("empty_response", "Gemini returned an empty text response.")
        return "\n".join(texts)

    async def _post_generate_content(self, client: httpx.AsyncClient, request_body: dict) -> httpx.Response:
        url = f"{_GEMINI_API_BASE}/{self.model}:generateContent"
        return await client.post(
            url,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self._api_key,
            },
            json=request_body,
        )

    async def generate_from_prompt(
        self,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.2,
    ) -> str:
        """Send a structured system + user prompt to the configured Gemini model."""
        if not self.is_configured:
            raise GeminiServiceError(
                "unconfigured",
                "GEMINI_API_KEY is not configured.",
            )

        request_body = {
            "systemInstruction": {
                "parts": [{"text": system_instruction}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user_prompt}],
                }
            ],
            "generationConfig": {
                "temperature": temperature,
            },
        }

        try:
            if self._client is not None:
                response = await self._post_generate_content(self._client, request_body)
            else:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await self._post_generate_content(client, request_body)
        except httpx.TimeoutException as exc:
            logger.warning("Gemini API request timed out for model %s.", self.model)
            raise GeminiServiceError("timeout", "Gemini API request timed out.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Gemini API network error: %s", type(exc).__name__)
            raise GeminiServiceError("network_error", "Failed to connect to the Gemini API.") from exc

        if response.status_code >= 400:
            error_msg = f"Gemini API returned HTTP {response.status_code}."
            try:
                err_detail = response.json().get("error", {}).get("message")
                if isinstance(err_detail, str) and err_detail.strip():
                    error_msg = f"Gemini API error ({response.status_code}): {err_detail.strip()}"
            except ValueError:
                pass
            logger.warning("Gemini API failure: HTTP %s", response.status_code)
            raise GeminiServiceError("api_error", error_msg)

        try:
            data = response.json()
        except ValueError as exc:
            raise GeminiServiceError("invalid_response", "Gemini API returned invalid JSON.") from exc

        return self._extract_response_text(data)

    async def summarize_and_answer(self, query: str, context: str = "") -> str:
        """Generate a grounded answer using the configured Gemini model."""
        return await self.generate_from_prompt(
            system_instruction=_GROUNDING_SYSTEM_INSTRUCTION,
            user_prompt=self._build_user_prompt(query=query, context=context),
            temperature=0.2,
        )
