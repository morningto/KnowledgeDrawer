"""Abstract base class for fetchers."""

from abc import ABC, abstractmethod
from knowledgedrawer.models import RawContent


class BaseFetcher(ABC):
    @abstractmethod
    def fetch(self, source: str) -> RawContent:
        """Fetch content from the given source and return a RawContent object."""
        ...
