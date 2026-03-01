"""DOCX fetcher: extract text using python-docx."""

from pathlib import Path
import docx

from knowledgedrawer.models import RawContent
from .base import BaseFetcher


class DocxFetcher(BaseFetcher):
    def fetch(self, source: str) -> RawContent:
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"DOCX not found: {source}")

        doc = docx.Document(source)

        parts: list[str] = []

        # Extract paragraphs (preserving heading hierarchy)
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text.strip())

        # Extract table content
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(
                    cell.text.strip() for cell in row.cells if cell.text.strip()
                )
                if row_text:
                    parts.append(row_text)

        text = "\n\n".join(parts)

        # Try to get title from core properties
        props = doc.core_properties
        title = props.title or path.stem
        author = props.author or ""

        metadata = {}
        if author:
            metadata["author"] = author
        if props.created:
            metadata["created"] = str(props.created)

        return RawContent(
            source=source,
            source_type="docx",
            title=str(title),
            text=text,
            metadata=metadata,
        )
