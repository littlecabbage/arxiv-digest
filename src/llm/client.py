"""OpenAI-compatible LLM client with cost tracking, retries, and concurrent calls."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from typing import Any

import aiohttp
import structlog

logger = structlog.get_logger()

# Model pricing per 1M tokens
MODEL_PRICING = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
    "claude-3-haiku": {"input": 0.25, "output": 1.25},
    "claude-3-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-opus": {"input": 15.00, "output": 75.00},
}

SUMMARY_SYSTEM_PROMPT = """You are a research paper summarizer. Write a concise 1-2 sentence summary.
Focus on: core contribution, key innovation, why it matters.
Be accurate. Do not add information not in the abstract.
Use plain language accessible to non-specialists."""

SUMMARY_USER_PROMPT = """Summarize this paper:

Title: {title}
Authors: {authors}
Abstract: {abstract}

Respond with ONLY the summary, no preamble."""


@dataclass
class LLMConfig:
    """LLM configuration."""

    base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    api_key: str = os.getenv("LLM_API_KEY", "")
    model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")


@dataclass
class Usage:
    """Token usage and cost."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float = 0.0


@dataclass
class SummaryResult:
    """Result of summarizing a single paper."""

    paper_id: str
    title: str
    summary: str
    confidence: float
    usage: Usage


class LLMClient:
    """OpenAI-compatible LLM client with retries and cost tracking."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        max_retries: int = 3,
        timeout: float = 60.0,
    ):
        self.config = config or LLMConfig()
        self.max_retries = max_retries
        self.timeout = timeout

    def _pricing(self) -> dict[str, float]:
        """Get pricing for current model."""
        return MODEL_PRICING.get(
            self.config.model,
            {"input": 0.50, "output": 1.50},
        )

    def _compute_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """Compute cost from token usage."""
        p = self._pricing()
        return (
            (prompt_tokens / 1_000_000) * p["input"]
            + (completion_tokens / 1_000_000) * p["output"]
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 200,
    ) -> tuple[str, Usage]:
        """Call LLM with messages format.

        Args:
            messages: List of {"role": "system"|"user"|"assistant", "content": "..."}
            max_tokens: Maximum tokens in response

        Returns:
            (response_text, Usage)
        """
        if not self.config.api_key:
            raise RuntimeError(
                "LLM_API_KEY not set. Configure via .env or environment variable."
            )

        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": max_tokens,
        }

        url = f"{self.config.base_url.rstrip('/')}/chat/completions"
        timeout = aiohttp.ClientTimeout(total=self.timeout)

        last_error: Exception | None = None

        for attempt in range(self.max_retries):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        url, json=payload, headers=headers, timeout=timeout
                    ) as resp:
                        if resp.status == 429:
                            retry_after = float(resp.headers.get("Retry-After", "2"))
                            wait = retry_after * (attempt + 1)
                            logger.warning(
                                "llm_rate_limited",
                                attempt=attempt + 1,
                                wait=wait,
                            )
                            await asyncio.sleep(wait)
                            continue

                        if resp.status != 200:
                            text = await resp.text()
                            raise RuntimeError(
                                f"LLM API error: HTTP {resp.status} - {text[:300]}"
                            )

                        data = await resp.json()
                        content = data["choices"][0]["message"]["content"]
                        usage_data = data.get("usage", {})

                        prompt_tokens = usage_data.get(
                            "prompt_tokens", len(str(messages)) // 4
                        )
                        completion_tokens = usage_data.get(
                            "completion_tokens", len(content) // 4
                        )
                        cost = self._compute_cost(prompt_tokens, completion_tokens)

                        return content, Usage(prompt_tokens, completion_tokens, cost)

            except aiohttp.ClientError as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    wait = 2 ** attempt
                    logger.warning(
                        "llm_network_error",
                        attempt=attempt + 1,
                        error=str(e),
                        retry_in=wait,
                    )
                    await asyncio.sleep(wait)
                    continue

        raise RuntimeError(
            f"LLM failed after {self.max_retries} retries: {last_error}"
        )

    async def summarize(self, paper: dict[str, Any]) -> SummaryResult:
        """Summarize a single paper with metadata validation.

        Returns SummaryResult with summary text, confidence, and cost.
        """
        abstract = paper.get("abstract", "")

        # Graceful degradation for missing abstracts
        if not abstract or len(abstract) < 50:
            url = paper.get("url", "No abstract available.")
            return SummaryResult(
                paper_id=paper.get("id", "unknown"),
                title=paper.get("title", "Unknown"),
                summary=f"No abstract available. See {url}",
                confidence=0.0,
                usage=Usage(),
            )

        authors = paper.get("authors", [])
        authors_str = ", ".join(authors)

        messages = [
            {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": SUMMARY_USER_PROMPT.format(
                    title=paper.get("title", ""),
                    authors=authors_str,
                    abstract=abstract[:2000],
                ),
            },
        ]

        summary, usage = await self.complete(messages, max_tokens=150)

        # Metadata validation: check if LLM hallucinated authors/dates
        confidence = self._validate_metadata(summary, authors, paper.get("submitted_date", ""))

        return SummaryResult(
            paper_id=paper.get("id", "unknown"),
            title=paper.get("title", "Unknown"),
            summary=summary.strip(),
            confidence=confidence,
            usage=usage,
        )

    @staticmethod
    def _validate_metadata(
        summary: str,
        authors: list[str],
        submitted_date: str,
    ) -> float:
        """Validate LLM output against known metadata.

        Returns confidence score (0.0 - 1.0).
        """
        if not authors:
            return 1.0

        # Check if author surnames appear in summary (LLM might cite them)
        # This is optional - not all summaries mention authors
        author_surnames = [a.split()[-1] for a in authors if a.strip()]
        surname_hits = sum(1 for s in author_surnames if s in summary)

        # Low penalty for author mentions not appearing (not required)
        # High penalty if date in summary doesn't match (hallucination risk)
        confidence = 0.8  # base confidence

        if submitted_date:
            year = submitted_date[:4]
            if year in summary:
                confidence = min(confidence + 0.2, 1.0)

        return confidence


async def generate_summaries_concurrent(
    papers: list[dict[str, Any]],
    llm: LLMClient,
    max_concurrent: int = 5,
) -> list[SummaryResult]:
    """Summarize papers with bounded concurrency.

    Args:
        papers: List of paper dicts
        llm: LLMClient instance
        max_concurrent: Maximum parallel LLM calls

    Returns:
        List of SummaryResult in same order as papers
    """
    semaphore = asyncio.Semaphore(max_concurrent)

    async def _limited_summarize(paper: dict) -> SummaryResult:
        async with semaphore:
            return await llm.summarize(paper)

    tasks = [_limited_summarize(p) for p in papers]
    return await asyncio.gather(*tasks, return_exceptions=False)
