"""Tests for Phase 2: LLM Summarization components."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch

from src.llm.client import (
    LLMClient,
    LLMConfig,
    Usage,
    SummaryResult,
    generate_summaries_concurrent,
    MODEL_PRICING,
)
from src.output.formatter import format_digest


# --- LLMClient Unit Tests ---

class TestLLMConfig:
    """Tests for LLMConfig."""

    def test_defaults_from_env(self):
        """Default config reads from environment."""
        config = LLMConfig()
        assert config.base_url == "https://api.openai.com/v1"
        assert config.model == "claude-3-haiku"

    def test_custom_config(self):
        """Custom config overrides defaults."""
        config = LLMConfig(
            base_url="http://localhost:8000/v1",
            api_key="sk-test",
            model="custom-model",
        )
        assert config.base_url == "http://localhost:8000/v1"
        assert config.api_key == "sk-test"
        assert config.model == "custom-model"


class TestUsage:
    """Tests for Usage dataclass."""

    def test_default_values(self):
        """Usage has sensible defaults."""
        usage = Usage()
        assert usage.prompt_tokens == 0
        assert usage.completion_tokens == 0
        assert usage.cost == 0.0

    def test_with_values(self):
        """Usage with actual values."""
        usage = Usage(prompt_tokens=100, completion_tokens=50, cost=0.001)
        assert usage.prompt_tokens == 100
        assert usage.completion_tokens == 50
        assert usage.cost == 0.001


class TestSummaryResult:
    """Tests for SummaryResult dataclass."""

    def test_result_fields(self):
        """All fields accessible."""
        usage = Usage(prompt_tokens=100, completion_tokens=50, cost=0.001)
        result = SummaryResult(
            paper_id="2404.12345",
            title="Test Paper",
            summary="A brief summary",
            confidence=0.9,
            usage=usage,
        )
        assert result.paper_id == "2404.12345"
        assert result.title == "Test Paper"
        assert result.summary == "A brief summary"
        assert result.confidence == 0.9
        assert result.usage.cost == 0.001


class TestLLMClient:
    """Tests for LLMClient."""

    def test_cost_computation(self):
        """Cost computed from pricing table."""
        config = LLMConfig(api_key="sk-test", model="gpt-4o-mini")
        client = LLMClient(config)

        cost = client._compute_cost(1000, 500)

        pricing = MODEL_PRICING["gpt-4o-mini"]
        expected = (1000 / 1_000_000) * pricing["input"] + (500 / 1_000_000) * pricing["output"]
        assert cost == pytest.approx(expected, abs=1e-9)

    def test_pricing_fallback_for_unknown_model(self):
        """Unknown model uses default pricing."""
        config = LLMConfig(api_key="sk-test", model="unknown-model-x")
        client = LLMClient(config)

        pricing = client._pricing()
        assert "input" in pricing
        assert "output" in pricing

    def test_no_api_key_raises(self):
        """Missing API key raises on complete()."""
        import asyncio
        config = LLMConfig(api_key="")
        client = LLMClient(config)

        with pytest.raises(RuntimeError, match="LLM_API_KEY not set"):
            asyncio.run(client.complete([{"role": "user", "content": "test"}]))

    @pytest.mark.asyncio
    async def test_summarize_missing_abstract(self):
        """Missing abstract gracefully degrades."""
        config = LLMConfig(api_key="sk-test")
        client = LLMClient(config)

        paper = {"id": "1234", "title": "Test", "authors": [], "abstract": "", "url": "http://example.com"}
        result = await client.summarize(paper)

        assert result.confidence == 0.0
        assert "No abstract" in result.summary
        assert result.usage.cost == 0.0

    @pytest.mark.asyncio
    async def test_summarize_short_abstract(self):
        """Abstract too short gracefully degrades."""
        config = LLMConfig(api_key="sk-test")
        client = LLMClient(config)

        paper = {"id": "1234", "title": "Test", "authors": [], "abstract": "short", "url": "http://example.com"}
        result = await client.summarize(paper)

        assert result.confidence == 0.0

    def test_validate_metadata_base_confidence(self):
        """Base confidence is 0.8."""
        confidence = LLMClient._validate_metadata("summary text", ["Author One"], "2024-01-01")
        assert confidence == 0.8

    def test_validate_metadata_year_match(self):
        """Year match increases confidence to 0.9."""
        confidence = LLMClient._validate_metadata(
            "This 2024 paper proposes X", ["Author One"], "2024-04-01"
        )
        assert confidence == 0.9

    def test_validate_metadata_no_authors(self):
        """No authors returns 1.0."""
        confidence = LLMClient._validate_metadata("summary", [], "2024-01-01")
        assert confidence == 1.0

    def test_validate_metadata_year_mismatch(self):
        """Year mismatch keeps base confidence."""
        confidence = LLMClient._validate_metadata(
            "This is a paper", ["Author One"], "2024-04-01"
        )
        assert confidence == 0.8


class TestGenerateSummariesConcurrent:
    """Tests for concurrent summary generation."""

    @pytest.mark.asyncio
    async def test_empty_papers(self):
        """Empty list returns empty results."""
        config = LLMConfig(api_key="sk-test")
        client = LLMClient(config)

        results = await generate_summaries_concurrent([], client)
        assert results == []

    @pytest.mark.asyncio
    async def test_missing_abstracts_returned(self):
        """Papers with missing abstracts still included."""
        config = LLMConfig(api_key="sk-test")
        client = LLMClient(config)

        papers = [
            {"id": "1", "title": "A", "authors": [], "abstract": "", "url": "http://1"},
            {"id": "2", "title": "B", "authors": [], "abstract": "", "url": "http://2"},
        ]

        results = await generate_summaries_concurrent(papers, client)
        assert len(results) == 2
        assert all(r.confidence == 0.0 for r in results)


# --- Formatter Tests ---

class TestFormatDigest:
    """Tests for format_digest."""

    def _make_results(self):
        """Helper to create test results."""
        return [
            SummaryResult(
                paper_id="2404.12345",
                title="Paper One",
                summary="A great summary",
                confidence=0.9,
                usage=Usage(prompt_tokens=100, completion_tokens=20, cost=0.0005),
            ),
            SummaryResult(
                paper_id="2404.67890",
                title="Paper Two",
                summary="Another summary",
                confidence=0.5,
                usage=Usage(prompt_tokens=80, completion_tokens=15, cost=0.0004),
            ),
        ]

    def test_frontmatter_present(self):
        """Markdown has frontmatter."""
        md = format_digest(self._make_results(), "machine learning")
        assert md.startswith("---")
        assert "title:" in md
        assert "papers: 2" in md

    def test_paper_titles_present(self):
        """All paper titles in output."""
        md = format_digest(self._make_results(), "ml")
        assert "Paper One" in md
        assert "Paper Two" in md

    def test_summaries_present(self):
        """Summaries in output."""
        md = format_digest(self._make_results(), "ml")
        assert "A great summary" in md
        assert "Another summary" in md

    def test_confidence_flag(self):
        """Low confidence papers get warning flag."""
        md = format_digest(self._make_results(), "ml")
        assert "⚠" in md

    def test_cost_in_output(self):
        """Total cost calculated."""
        md = format_digest(self._make_results(), "ml")
        assert "$" in md

    def test_empty_results(self):
        """Empty results produces valid output."""
        md = format_digest([], "test")
        assert "papers: 0" in md

    def test_arxiv_links_present(self):
        """arXiv links in output."""
        md = format_digest(self._make_results(), "ml")
        assert "2404.12345" in md
        assert "2404.67890" in md
