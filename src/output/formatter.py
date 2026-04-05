"""Markdown digest formatter."""

from datetime import datetime, timezone
from typing import Any


def format_digest(
    papers: list[dict[str, Any]],
    query: str,
    total_cost: float,
) -> str:
    """Format papers into a Markdown digest."""
    now = datetime.now(timezone.utc).isoformat()

    lines = [
        "---",
        f"title: 'arXiv Digest: {query}'",
        f"date: {now}",
        f"papers: {len(papers)}",
        f"cost: ${total_cost:.4f}",
        "---\n",
        f"# arXiv Digest: {query}\n",
    ]

    for p in papers:
        confidence = p.get("confidence", 1.0)
        flag = "⚠️ " if confidence < 0.8 else ""
        authors = p.get("authors", [])
        author_str = ", ".join(authors[:3])
        if len(authors) > 3:
            author_str += " et al."

        lines.extend([
            f"## {flag}{p['title']}\n",
            f"**Authors:** {author_str}\n",
            f"**Summary:** {p.get('summary', p.get('abstract', 'No summary available'))}\n",
            f"[View on arXiv]({p['url']})\n",
            f"*Confidence: {confidence:.0%}*\n",
            "---\n",
        ])

    lines.append(f"\n**Total cost:** ${total_cost:.4f}\n")

    return "\n".join(lines)
