"""Tests for arXiv API client."""

from __future__ import annotations

import pytest


SAMPLE_ARXIV_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <link href="http://arxiv.org/api/query" rel="self" type="application/atom+xml"/>
  <title type="html">ArXiv Query</title>
  <entry>
    <id>http://arxiv.org/abs/2404.12345v1</id>
    <title>A Machine Learning Approach to Novel Research</title>
    <summary>This paper presents a novel approach to machine learning.</summary>
    <author><name>John Smith</name></author>
    <author><name>Jane Doe</name></author>
    <published>2026-04-01T12:00:00Z</published>
    <link href="http://arxiv.org/abs/2404.12345v1" rel="alternate" type="text/html"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2404.67890v2</id>
    <title>Deep Learning for Image Recognition</title>
    <summary>We propose a new method for image recognition.</summary>
    <author><name>Alice Johnson</name></author>
    <published>2026-04-02T15:30:00Z</published>
    <link href="http://arxiv.org/abs/2404.67890v2" rel="alternate" type="text/html"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2403.11111v1</id>
    <title>WITHDRAWN: This Paper Has Issues</title>
    <summary>This paper has been withdrawn.</summary>
    <author><name>Bob Wilson</name></author>
    <published>2026-03-15T10:00:00Z</published>
    <link href="http://arxiv.org/abs/2403.11111v1" rel="alternate" type="text/html"/>
  </entry>
</feed>"""

SAMPLE_PAPERS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2404.12345v1</id>
    <title>Test Paper Title</title>
    <summary>This is a test abstract.</summary>
    <author><name>Test Author</name></author>
    <published>2026-04-05T12:00:00Z</published>
  </entry>
</feed>"""


class TestArxivParser:
    """Tests for ArxivParser."""

    def test_parse_single_paper(self):
        """Test parsing a single paper."""
        from src.arxiv.parser import ArxivParser

        papers = ArxivParser.parse(SAMPLE_PAPERS_XML)

        assert len(papers) == 1
        paper = papers[0]
        assert paper.id == "2404.12345"
        assert paper.title == "Test Paper Title"
        assert paper.authors == ["Test Author"]
        assert paper.abstract == "This is a test abstract."
        assert paper.version == 1
        assert paper.is_withdrawn is False

    def test_parse_multiple_papers(self):
        """Test parsing multiple papers."""
        from src.arxiv.parser import ArxivParser

        papers = ArxivParser.parse(SAMPLE_ARXIV_XML)

        assert len(papers) == 3
        assert papers[0].id == "2404.12345"
        assert papers[0].authors == ["John Smith", "Jane Doe"]
        assert papers[1].id == "2404.67890"
        assert papers[1].version == 2

    def test_parse_withdrawn_paper(self):
        """Test that withdrawn papers are detected."""
        from src.arxiv.parser import ArxivParser

        papers = ArxivParser.parse(SAMPLE_ARXIV_XML)

        withdrawn = [p for p in papers if p.is_withdrawn]
        assert len(withdrawn) == 1
        assert withdrawn[0].id == "2403.11111"

    def test_parse_empty_xml(self):
        """Test parsing empty XML returns empty list."""
        from src.arxiv.parser import ArxivParser

        empty_xml = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
</feed>"""
        papers = ArxivParser.parse(empty_xml)
        assert papers == []

    def test_parse_invalid_xml(self):
        """Test that invalid XML returns empty list with warning."""
        from src.arxiv.parser import ArxivParser

        papers = ArxivParser.parse("<invalid>xml</invalid>")
        assert papers == []


class TestPaperModel:
    """Tests for Paper dataclass."""

    def test_to_dict(self):
        """Test Paper serialization to dict."""
        from src.types.paper import Paper

        paper = Paper(
            id="2404.12345",
            title="Test Title",
            authors=["Author One", "Author Two"],
            abstract="Test abstract",
            submitted_date="2026-04-05T12:00:00Z",
            url="https://arxiv.org/abs/2404.12345",
            is_withdrawn=False,
            version=1,
        )

        d = paper.to_dict()
        assert d["id"] == "2404.12345"
        assert d["title"] == "Test Title"
        assert d["authors"] == ["Author One", "Author Two"]
        assert d["is_withdrawn"] is False
        assert d["version"] == 1

    def test_str_representation(self):
        """Test Paper string representation."""
        from src.types.paper import Paper

        paper = Paper(
            id="2404.12345",
            title="Test Paper",
            authors=["Author One", "Author Two", "Author Three"],
            abstract="Abstract",
            submitted_date="2026-04-05T12:00:00Z",
            url="https://arxiv.org/abs/2404.12345",
        )

        s = str(paper)
        assert "Test Paper" in s
        assert "Author One" in s
        assert "et al." in s
        assert "2404.12345" in s


class TestArxivClientUnit:
    """Unit tests for ArxivClient (mocked)."""

    @pytest.mark.asyncio
    async def test_client_initialization(self):
        """Test client initializes with correct defaults."""
        from src.arxiv.client import ArxivClient

        client = ArxivClient()

        assert client._delay_seconds == 3.0
        assert client._max_retries == 5
        assert client.is_circuit_open is False

    @pytest.mark.asyncio
    async def test_client_custom_settings(self):
        """Test client with custom settings."""
        from src.arxiv.client import ArxivClient

        client = ArxivClient(
            delay_seconds=5.0,
            max_retries=3,
            circuit_breaker_threshold=3,
        )

        assert client._delay_seconds == 5.0
        assert client._max_retries == 3
        assert client._circuit_threshold == 3
