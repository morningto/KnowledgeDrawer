"""Plain text fetcher."""

from pathlib import Path

from knowledgedrawer.models import RawContent
from .base import BaseFetcher


class TxtFetcher(BaseFetcher):
    def fetch(self, source: str) -> RawContent:
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {source}")

        text = path.read_text(encoding="utf-8", errors="replace")

        return RawContent(
            source=source,
            source_type="txt",
            title=path.stem,
            text=text,
            metadata={"file_size": path.stat().st_size},
        )
