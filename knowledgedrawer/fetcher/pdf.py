"""PDF fetcher: extract text using pdfplumber."""

from pathlib import Path
import pdfplumber

from knowledgedrawer.models import RawContent
from .base import BaseFetcher


class PdfFetcher(BaseFetcher):
    def fetch(self, source: str) -> RawContent:
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"PDF not found: {source}")

        pages_text: list[str] = []
        metadata: dict = {}

        with pdfplumber.open(source) as pdf:
            metadata["page_count"] = len(pdf.pages)
            if pdf.metadata:
                metadata.update({k: v for k, v in pdf.metadata.items() if v})

            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    pages_text.append(page_text)

        text = "\n\n".join(pages_text)
        title = (
            metadata.get("Title")
            or metadata.get("title")
            or path.stem
        )

        return RawContent(
            source=source,
            source_type="pdf",
            title=str(title),
            text=text,
            metadata=metadata,
        )
