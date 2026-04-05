"""Parse arXiv Atom XML responses into Paper objects."""

from __future__ import annotations

import re
import structlog
from src.types.paper import Paper

logger = structlog.get_logger()


class ArxivParser:
    """Parse arXiv Atom XML responses into Paper objects."""

    # XML parsing patterns (class-level for Python < 3.11 compatibility)
    ENTRY_PATTERN = re.compile(r"<entry>(.*?)</entry>", re.DOTALL)
    TITLE_PATTERN = re.compile(r"<title[^>]*>(.*?)</title>", re.DOTALL)
    SUMMARY_PATTERN = re.compile(r"<summary[^>]*>(.*?)</summary>", re.DOTALL)
    ID_PATTERN = re.compile(r"<id>.*?/abs/([^<]+)</id>")
    PUBLISHED_PATTERN = re.compile(r"<published>([^<]+)</published>")
    AUTHOR_PATTERN = re.compile(r"<author>.*?<name>([^<]+)</name>", re.DOTALL)
    WITHDRAWN_PATTERN = re.compile(r"WITHDRAWN", re.IGNORECASE)

    @classmethod
    def parse(cls, xml_string: str) -> list[Paper]:
        """Parse XML string into list of Paper objects."""
        papers = []

        for entry_match in cls.ENTRY_PATTERN.finditer(xml_string):
            entry = entry_match.group(1)
            try:
                paper = cls._parse_entry(entry)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.warning("parse_entry_failed", error=str(e))

        return papers

    @classmethod
    def _parse_entry(cls, entry: str) -> Paper | None:
        """Parse a single entry XML block into a Paper object."""
        # Extract arXiv ID
        id_match = cls.ID_PATTERN.search(entry)
        if not id_match:
            return None
        raw_id = id_match.group(1)

        # Extract and parse ID for version
        version = 1
        if "v" in raw_id:
            parts = raw_id.rsplit("v", 1)
            raw_id = parts[0]
            try:
                version = int(parts[-1])
            except ValueError:
                version = 1

        # Extract title
        title = cls._clean_text(cls.TITLE_PATTERN.search(entry))

        # Extract abstract
        abstract = cls._clean_text(cls.SUMMARY_PATTERN.search(entry))

        # Extract authors
        authors = cls.AUTHOR_PATTERN.findall(entry)

        # Extract submitted date (already in ISO8601 UTC from arXiv)
        published_match = cls.PUBLISHED_PATTERN.search(entry)
        submitted_date = published_match.group(1) if published_match else ""

        # Check for withdrawn status
        is_withdrawn = bool(cls.WITHDRAWN_PATTERN.search(entry))

        return Paper(
            id=raw_id,
            title=title,
            authors=authors,
            abstract=abstract,
            submitted_date=submitted_date,
            url=f"https://arxiv.org/abs/{raw_id}",
            is_withdrawn=is_withdrawn,
            version=version,
        )

    @staticmethod
    def _clean_text(match) -> str:
        """Extract text from regex match and normalize whitespace."""
        if not match:
            return ""
        text = match.group(1)
        # Normalize whitespace: collapse multiple spaces/newlines
        return " ".join(text.split())
