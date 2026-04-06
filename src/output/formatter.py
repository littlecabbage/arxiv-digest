"""Markdown digest formatter."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.llm.client import SummaryResult


def format_digest(
    results: list[SummaryResult],
    query: str,
) -> str:
    """Format summarization results into a Markdown digest.

    Args:
        results: List of SummaryResult from LLM summarization
        query: Original search query

    Returns:
        Complete Markdown string
    """
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total_cost = sum(r.usage.cost for r in results)
    total_prompt = sum(r.usage.prompt_tokens for r in results)
    total_completion = sum(r.usage.completion_tokens for r in results)

    lines = [
        "---",
        f'title: "arXiv Digest: {query}"',
        f"date: {now}",
        f"papers: {len(results)}",
        f"total_cost_usd: {total_cost:.4f}",
        f"total_tokens: {total_prompt + total_completion}",
        "---\n",
        f"# arXiv Digest: {query}\n",
        f"*Generated {now}*\n",
    ]

    for r in results:
        confidence_flag = "⚠️ " if r.confidence < 0.8 else ""
        cost_str = f"${r.usage.cost:.6f}" if r.usage.cost > 0 else "skipped"

        lines.extend([
            f"## {confidence_flag}{r.title}\n",
            f"**Summary:** {r.summary}\n",
            f"*Confidence: {r.confidence:.0%} | Tokens: {r.usage.prompt_tokens + r.usage.completion_tokens} | Cost: {cost_str}*\n",
            f"[arXiv](https://arxiv.org/abs/{r.paper_id})\n",
            "---\n",
        ])

    # Footer with cost breakdown
    lines.extend([
        "\n## Cost Summary\n",
        f"- Papers: {len(results)}",
        f"- Input tokens: {total_prompt:,}",
        f"- Output tokens: {total_completion:,}",
        f"- **Total cost: ${total_cost:.4f}**\n",
    ])

    return "\n".join(lines)
