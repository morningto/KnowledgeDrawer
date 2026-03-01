"""Fetcher module: extract raw text from web/PDF/DOCX/TXT sources."""

from .base import BaseFetcher
from .web import WebFetcher
from .pdf import PdfFetcher
from .docx import DocxFetcher
from .txt import TxtFetcher


def get_fetcher(source: str) -> BaseFetcher:
    """Return the appropriate fetcher for the given source."""
    s = source.lower()
    if s.startswith("http://") or s.startswith("https://"):
        return WebFetcher()
    elif s.endswith(".pdf"):
        return PdfFetcher()
    elif s.endswith(".docx"):
        return DocxFetcher()
    else:
        return TxtFetcher()


__all__ = [
    "BaseFetcher",
    "WebFetcher",
    "PdfFetcher",
    "DocxFetcher",
    "TxtFetcher",
    "get_fetcher",
]
