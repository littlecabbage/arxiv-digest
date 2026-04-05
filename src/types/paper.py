"""Paper data model for arXiv papers."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Paper:
    """Represents an arXiv paper with metadata."""

    id: str
    title: str
    authors: list[str]
    abstract: str
    submitted_date: str  # ISO8601 UTC
    url: str
    is_withdrawn: bool = False
    version: int = 1

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "submitted_date": self.submitted_date,
            "url": self.url,
            "is_withdrawn": self.is_withdrawn,
            "version": self.version,
        }

    def __str__(self) -> str:
        """Human-readable representation."""
        status = "[WITHDRAWN] " if self.is_withdrawn else ""
        authors = ", ".join(self.authors[:2])
        if len(self.authors) > 2:
            authors += " et al."
        return f"{status}{self.title}\n  {authors}\n  {self.submitted_date[:10]} | {self.url}"
