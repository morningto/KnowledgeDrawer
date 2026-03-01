"""Web fetcher: extract text from URLs using requests + BeautifulSoup."""

import re
import requests
from bs4 import BeautifulSoup

from knowledgedrawer.models import RawContent
from .base import BaseFetcher

# Tags to remove entirely (navigation, ads, boilerplate)
_NOISE_TAGS = [
    "nav", "header", "footer", "aside", "script", "style",
    "noscript", "iframe", "form", "button", "input", "select",
    "textarea", "advertisement", "ads",
]

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


class WebFetcher(BaseFetcher):
    def fetch(self, source: str) -> RawContent:
        response = requests.get(source, headers=_HEADERS, timeout=30)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "lxml")

        # Extract title
        title = ""
        if soup.title and soup.title.string:
            title = soup.title.string.strip()

        # Extract metadata
        meta_desc = soup.find("meta", attrs={"name": "description"})
        description = meta_desc["content"] if meta_desc and meta_desc.get("content") else ""

        # Remove noise elements
        for tag in _NOISE_TAGS:
            for el in soup.find_all(tag):
                el.decompose()

        # Try to find main content area
        main = (
            soup.find("main")
            or soup.find("article")
            or soup.find(id=re.compile(r"(content|main|article)", re.I))
            or soup.find(class_=re.compile(r"(content|main|article|post)", re.I))
            or soup.body
        )

        if main is None:
            main = soup

        text = main.get_text(separator="\n")
        # Collapse multiple blank lines
        text = re.sub(r"\n{3,}", "\n\n", text).strip()

        return RawContent(
            source=source,
            source_type="web",
            title=title,
            text=text,
            metadata={"description": description, "url": source},
        )
