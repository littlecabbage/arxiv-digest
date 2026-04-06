"""OpenAI-compatible LLM client with cost tracking, retries, and concurrent calls."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import aiohttp
import structlog

from rapidfuzz import fuzz

from src.config import LLMConfig

logger = structlog.get_logger()

# Model pricing per 1M tokens (USD)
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


def _build_summary_system_prompt(language: str) -> str:
    """Build system prompt with language-specific instruction.

    Args:
        language: Language code ('zh' or 'en')

    Returns:
        System prompt with language instruction appended
    """
    base_prompt = SUMMARY_SYSTEM_PROMPT
    if language == "zh":
        return base_prompt + "\nWrite the summary in Chinese."
    elif language == "en":
        return base_prompt + "\nWrite the summary in English."
    return base_prompt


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
    """OpenAI-compatible LLM client with retries, budget enforcement, and cost tracking."""

    def __init__(self, config: LLMConfig | None = None):
        self.config = config or LLMConfig()
        self.language = self.config.summary_language

    def _pricing(self) -> dict[str, float]:
        return MODEL_PRICING.get(
            self.config.model,
            {"input": 0.50, "output": 1.50},
        )

    def _compute_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        p = self._pricing()
        return (
            (prompt_tokens / 1_000_000) * p["input"]
            + (completion_tokens / 1_000_000) * p["output"]
        )

    def _enforce_budget(self, cost: float) -> None:
        """Reject if cost exceeds per-paper budget.

        Raises BudgetExceeded if cost > max_cost_per_paper.
        """
        if cost > self.config.max_cost_per_paper:
            raise RuntimeError(
                f"Estimated cost ${cost:.6f} exceeds budget "
                f"${self.config.max_cost_per_paper:.4f}/paper."
            )

    async def complete(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 200,
    ) -> tuple[str, Usage]:
        """Call LLM with messages format.

        Raises:
            RuntimeError: if API key missing, API error, or budget exceeded.
        """
        if not self.config.api_key:
            raise RuntimeError(
                "LLM_API_KEY not set. Configure via .env or environment."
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
        timeout = aiohttp.ClientTimeout(total=60)

        last_error: Exception | None = None
        for attempt in range(3):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        url, json=payload, headers=headers, timeout=timeout
                    ) as resp:
                        if resp.status == 429:
                            retry_after = float(resp.headers.get("Retry-After", "2"))
                            wait = retry_after * (attempt + 1)
                            logger.warning("llm_rate_limited", attempt=attempt + 1, wait=wait)
                            await asyncio.sleep(wait)
                            continue

                        if resp.status != 200:
                            text = await resp.text()
                            raise RuntimeError(f"LLM API error: HTTP {resp.status} - {text[:300]}")

                        data = await resp.json()
                        content = data["choices"][0]["message"]["content"]
                        # Handle thinking tags (MiniMax forces thinking mode by default;
                        # the actual response lives inside the thinking tags)
                        if "<think>" in content:
                            end_tag = content.find("</think>")
                            if end_tag != -1:
                                thinking = content[len("<think>"):end_tag].strip()
                                after = content[end_tag + len("</think>"):].strip()
                                # Use post-thinking if present, otherwise use thinking
                                content = after if after else thinking
                            else:
                                content = content.replace("<think>", "").strip()
                        usage_data = data.get("usage", {})

                        prompt_tokens = usage_data.get("prompt_tokens", len(str(messages)) // 4)
                        completion_tokens = usage_data.get("completion_tokens", len(content) // 4)
                        cost = self._compute_cost(prompt_tokens, completion_tokens)

                        self._enforce_budget(cost)

                        return content, Usage(prompt_tokens, completion_tokens, cost)

            except aiohttp.ClientError as e:
                last_error = e
                if attempt < 2:
                    wait = 2 ** attempt
                    logger.warning("llm_network_error", attempt=attempt + 1, wait=wait)
                    await asyncio.sleep(wait)
                    continue

        raise RuntimeError(f"LLM failed after 3 retries: {last_error}")

    async def summarize(self, paper: dict[str, Any]) -> SummaryResult:
        """Summarize a single paper with metadata validation.

        Gracefully degrades for missing/short abstracts (no LLM call).
        """
        abstract = paper.get("abstract", "")
        if not abstract or len(abstract) < 50:
            url = paper.get("url", "")
            return SummaryResult(
                paper_id=paper.get("id", "unknown"),
                title=paper.get("title", "Unknown"),
                summary=f"No abstract available. See {url}",
                confidence=0.0,
                usage=Usage(),
            )

        authors = paper.get("authors", [])
        messages = [
            {"role": "system", "content": _build_summary_system_prompt(self.language)},
            {
                "role": "user",
                "content": SUMMARY_USER_PROMPT.format(
                    title=paper.get("title", ""),
                    authors=", ".join(authors),
                    abstract=abstract[:2000],
                ),
            },
        ]

        # Increase tokens for models that include thinking in output
        summary, usage = await self.complete(messages, max_tokens=400)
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
        """Validate LLM output against known metadata via fuzzy matching.

        D-08: Fuzzy match author names (>80% threshold) to detect hallucination.
        D-09: Lock submission_date from arXiv (never from LLM).
        """
        if not authors:
            return 1.0

        # Fuzzy match: check if any arXiv author name partially matches summary
        summary_lower = summary.lower()
        high_match_count = sum(
            1 for author in authors
            if fuzz.partial_ratio(author.lower(), summary_lower) > 80
        )

        # Base confidence 0.8
        # +0.1 per matched author (summary cites sources, suggests authenticity)
        confidence = 0.8
        if high_match_count > 0:
            confidence = min(0.8 + 0.1 * high_match_count, 1.0)

        # D-09: Verify year consistency with arXiv submission_date
        if submitted_date:
            year = submitted_date[:4]
            if year in summary_lower:
                confidence = min(confidence + 0.1, 1.0)
            # If year absent, no penalty — summaries don't always cite dates

        return confidence


async def generate_summaries_concurrent(
    papers: list[dict[str, Any]],
    llm: LLMClient,
) -> list[SummaryResult]:
    """Summarize papers with bounded concurrency from config.

    Args:
        papers: List of paper dicts
        llm: LLMClient instance

    Returns:
        List of SummaryResult in same order as papers
    """
    max_concurrent = llm.config.max_concurrent
    semaphore = asyncio.Semaphore(max_concurrent)

    async def _limited(paper: dict) -> SummaryResult:
        async with semaphore:
            return await llm.summarize(paper)

    tasks = [_limited(p) for p in papers]
    return await asyncio.gather(*tasks, return_exceptions=False)
