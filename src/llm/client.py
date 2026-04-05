"""OpenAI-compatible LLM client with cost tracking."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import aiohttp
import structlog

logger = structlog.get_logger()

# Model pricing per 1M tokens (approximate)
MODEL_PRICING = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
    "claude-3-haiku": {"input": 0.25, "output": 1.25},
    "claude-3-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-opus": {"input": 15.00, "output": 75.00},
}


@dataclass
class LLMConfig:
    """LLM configuration from environment."""

    base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    api_key: str = os.getenv("LLM_API_KEY", "")
    model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")


@dataclass
class Usage:
    """Token usage and cost tracking."""

    prompt_tokens: int
    completion_tokens: int
    cost: float


class LLMClient:
    """OpenAI-compatible LLM client with cost tracking."""

    def __init__(self, config: LLMConfig | None = None):
        self.config = config or LLMConfig()

    async def complete(
        self,
        prompt: str,
        max_tokens: int = 200,
    ) -> tuple[str, Usage]:
        """Generate completion and return text + usage stats."""
        if not self.config.api_key:
            raise RuntimeError(
                "LLM_API_KEY not set. Set it in .env or environment."
            )

        # Estimate tokens (rough: 1 token ≈ 4 chars)
        prompt_tokens = len(prompt) // 4
        completion_tokens = max_tokens

        # Get pricing
        pricing = MODEL_PRICING.get(
            self.config.model, {"input": 0.50, "output": 1.50}
        )

        # Prepare request
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
        }

        try:
            url = f"{self.config.base_url.rstrip('/')}/chat/completions"
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=60)
                ) as resp:
                    if resp.status != 200:
                        text = await resp.text()
                        raise RuntimeError(
                            f"LLM API error: {resp.status} - {text[:200]}"
                        )

                    data = await resp.json()
                    content = data["choices"][0]["message"]["content"]

                    # Use actual usage if available
                    if "usage" in data:
                        prompt_tokens = data["usage"].get("prompt_tokens", prompt_tokens)
                        completion_tokens = data["usage"].get(
                            "completion_tokens", completion_tokens
                        )

                    input_cost = (prompt_tokens / 1_000_000) * pricing["input"]
                    output_cost = (completion_tokens / 1_000_000) * pricing["output"]
                    cost = input_cost + output_cost

                    return content, Usage(prompt_tokens, completion_tokens, cost)

        except aiohttp.ClientError as e:
            raise RuntimeError(f"Network error calling LLM: {e}") from e


async def generate_summary(paper: dict, llm: LLMClient) -> tuple[str, float]:
    """Generate summary with metadata validation.

    Returns: (summary_text, confidence_score)
    """
    abstract = paper.get("abstract", "")
    if not abstract or len(abstract) < 50:
        return paper.get("url", "No abstract available."), 0.0

    prompt = f"""Summarize this paper in 1-2 sentences.
Focus on: core contribution, key innovation, why it matters.

Title: {paper['title']}
Authors: {', '.join(paper.get('authors', []))}
Abstract: {abstract[:2000]}

Respond with ONLY the summary, no preamble."""

    summary, usage = await llm.complete(prompt)

    # Validate: check if author surnames appear in summary
    authors = paper.get("authors", [])
    if authors:
        author_mentions = sum(
            1 for a in authors if a.split()[-1] in summary
        )
        confidence = min(author_mentions / len(authors), 1.0)
    else:
        confidence = 1.0

    return summary, confidence
