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

    # Configure logging
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(
            -1 if verbose else 20  # DEBUG if verbose, INFO otherwise
        ),
    )

    try:
        # Validate inputs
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

        # Filter withdrawn if requested
        if skip_withdrawn:
            original_count = len(papers)
            papers = [p for p in papers if not p.is_withdrawn]
            if original_count > len(papers):
                click.echo(f"Skipped {original_count - len(papers)} withdrawn paper(s)")

        elapsed = time.time() - start_time

        # Display results
        click.echo(f"\n{'=' * 60}")
        click.echo(f"Found {len(papers)} paper(s) in {elapsed:.1f} seconds")
        click.echo(f"{'=' * 60}\n")

        if not papers:
            click.echo("No papers found. Try a different query.")
            return

        for paper in papers:
            _display_paper(paper)
            click.echo()

        # Save to file if requested
        if output:
            output_path = Path(output)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(
                    [p.to_dict() for p in papers],
                    f,
                    indent=2,
                    ensure_ascii=False,
                )

            click.echo(f"\nSaved to {output}")

    except RuntimeError as e:
        click.echo(f"Error: {e}", err=True)
        logger.error("search_failed", error=str(e))
        raise SystemExit(1) from e
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        logger.exception("unexpected_error")
        raise SystemExit(1) from e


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
