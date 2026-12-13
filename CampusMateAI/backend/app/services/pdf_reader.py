from typing import Optional


class PDFReaderService:
    """Scaffold service for downloading and extracting text from notice PDFs."""

    async def extract_text_from_url(self, pdf_url: str) -> Optional[str]:
        """Download a PDF from a public URL and return extracted plain text.

        Note: PDF parsing pipeline will be implemented in a later milestone.
        """
        _ = pdf_url
        return None
