"""arXiv Digest CLI - Click-based command line interface."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import click
import structlog

from src.arxiv.client import ArxivClient
from src.arxiv.parser import ArxivParser
from src.config import LLMConfig
from src.config import LLMConfig
from src.llm.client import LLMClient, generate_summaries_concurrent
from src.output.formatter import format_digest

logger = structlog.get_logger()


@click.group()
@click.version_option(version="0.1.0", prog_name="arxiv-digest")
def main() -> None:
    """arXiv Paper Digest - Fetch and summarize academic papers from arXiv."""
    pass


@main.command()
@click.option(
    "-q",
    "--query",
    required=True,
    help="Search query (e.g., 'all:machine learning' or 'cat:cs.AI')",
)
@click.option(
    "-d",
    "--days",
    default=7,
    type=int,
    help="Days back to search (default: 7)",
)
@click.option(
    "-m",
    "--max",
    "max_results",
    default=10,
    type=int,
    help="Maximum papers to fetch (default: 10)",
)
@click.option(
    "-o",
    "--output",
    type=click.Path(dir_okay=False, writable=True),
    help="Save JSON output to file",
)
@click.option(
    "--skip-withdrawn/--include-withdrawn",
    default=True,
    help="Skip withdrawn papers (default: skip)",
)
@click.option(
    "-v",
    "--verbose",
    is_flag=True,
    help="Enable verbose logging",
)
def search(
    query: str,
    days: int,
    max_results: int,
    output: str | None,
    skip_withdrawn: bool,
    verbose: bool,
) -> None:
    """Search arXiv for papers matching the query."""
    asyncio.run(_search_async(query, days, max_results, output, skip_withdrawn, verbose))


@main.command()
@click.option(
    "-q",
    "--query",
    required=True,
    help="Search query (e.g., 'machine learning')",
)
@click.option(
    "-m",
    "--max",
    "max_results",
    default=5,
    type=int,
    help="Maximum papers to summarize (default: 5)",
)
@click.option(
    "-o",
    "--output",
    type=click.Path(dir_okay=False, writable=True),
    help="Save Markdown digest to file",
)
@click.option(
    "--model",
    help="Override LLM model",
)
@click.option(
    "-l",
    "--language",
    type=click.Choice(["zh", "en"]),
    default=None,
    help="Summary language (zh=Chinese, en=English)",
)
def digest(
    query: str,
    max_results: int,
    output: str | None,
    model: str | None,
    language: str | None,
) -> None:
    """Generate LLM summaries for arXiv papers."""
    asyncio.run(_digest_async(query, max_results, output, model, language))


async def _search_async(
    query: str,
    days: int,
    max_results: int,
    output: str | None,
    skip_withdrawn: bool,
    verbose: bool,
) -> None:
    """Async implementation of search command."""
    start_time = time.time()

    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(
            -1 if verbose else 20,
        ),
    )

    try:
        if max_results <= 0:
            click.echo("Error: --max must be positive", err=True)
            raise SystemExit(1)
        if days <= 0:
            click.echo("Error: --days must be positive", err=True)
            raise SystemExit(1)

        client = ArxivClient()

        click.echo(f"Searching arXiv for: {query}")
        click.echo(f"Max results: {max_results}")

        papers = await client.search_all(query, max_results=max_results)

        if skip_withdrawn:
            original_count = len(papers)
            papers = [p for p in papers if not p.is_withdrawn]
            if original_count > len(papers):
                click.echo(f"Skipped {original_count - len(papers)} withdrawn paper(s)")

        elapsed = time.time() - start_time

        click.echo(f"\n{'=' * 60}")
        click.echo(f"Found {len(papers)} paper(s) in {elapsed:.1f} seconds")
        click.echo(f"{'=' * 60}\n")

        if not papers:
            click.echo("No papers found. Try a different query.")
            return

        for paper in papers:
            _display_paper(paper)
            click.echo()

        if output:
            output_path = Path(output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump([p.to_dict() for p in papers], f, indent=2, ensure_ascii=False)
            click.echo(f"\nSaved to {output}")

    except RuntimeError as e:
        click.echo(f"Error: {e}", err=True)
        logger.error("search_failed", error=str(e))
        raise SystemExit(1) from e
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        logger.exception("unexpected_error")
        raise SystemExit(1) from e


async def _digest_async(
    query: str,
    max_results: int,
    output: str | None,
    model: str | None,
    language: str | None,
) -> None:
    """Generate LLM summaries for papers."""
    start_time = time.time()

    try:
        if max_results <= 0:
            click.echo("Error: --max must be positive", err=True)
            raise SystemExit(1)

        config = LLMConfig()
        if model:
            config.model = model
        if language is not None:
            config.summary_language = language

        llm = LLMClient(config)
        arxiv = ArxivClient()

        language_name = config.ALLOWED_LANGUAGES.get(config.summary_language, config.summary_language)
        click.echo(f"Fetching papers for: {query}")
        click.echo(f"Using model: {config.model} (budget: ${config.max_cost_per_paper:.4f}/paper)")
        click.echo(f"Summary language: {language_name}")

        papers = await arxiv.search_all(query, max_results=max_results)
        papers = [p for p in papers if not p.is_withdrawn]

        if not papers:
            click.echo("No papers found.")
            return

        click.echo(f"Found {len(papers)} papers. Generating summaries (concurrent, max {config.max_concurrent})...\n")

        paper_dicts = [p.to_dict() for p in papers]
        results = await generate_summaries_concurrent(paper_dicts, llm)

        for r in results:
            status = click.style("✓", fg="green") if r.confidence >= 0.8 else click.style("⚠", fg="yellow")
            click.echo(f"  {status} {r.title[:60]}... (${r.usage.cost:.6f})")

        digest_md = format_digest(results, query)

        if output:
            Path(output).write_text(digest_md, encoding="utf-8")
            click.echo(f"\nSaved to {output}")
        else:
            click.echo(digest_md)

        elapsed = time.time() - start_time
        total_cost = sum(r.usage.cost for r in results)
        click.echo(f"\nCompleted in {elapsed:.1f}s | Total cost: ${total_cost:.4f}")

    except RuntimeError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        raise SystemExit(1)


def _display_paper(paper) -> None:
    """Display a single paper in the terminal."""
    status = click.style("[WITHDRAWN] ", fg="red") if paper.is_withdrawn else ""
    title = click.style(paper.title, bold=True)
    authors = ", ".join(paper.authors[:3])
    if len(paper.authors) > 3:
        authors += " et al."
    date = paper.submitted_date[:10]
    url = click.style(paper.url, fg="blue")

    click.echo(f"{status}{title}")
    click.echo(f"  {authors}")
    click.echo(f"  {date} | {url}")


if __name__ == "__main__":
    main()
