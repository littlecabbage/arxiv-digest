# Phase 1: Data Pipeline – Plan (Python)

**Phase:** 1  
**Name:** Data Pipeline – Fetch papers from arXiv API with CLI foundation and strict rate limiting  
**Language:** Python 3.11+  
**Created:** 2026-04-05  
**Status:** Ready to execute

---

## Frontmatter

```yaml
wave: 1
depends_on: []
files_modified:
  - pyproject.toml
  - src/cli.py
  - src/arxiv/client.py
  - src/arxiv/parser.py
  - src/types/paper.py
  - src/config.py
autonomous: true
requirements_addressed:
  - FUNC-001: CLI argument parsing
  - FUNC-002: arXiv API integration
  - FUNC-003: Retrieve metadata
  - FUNC-004: Rate limiting
  - FUNC-005: Pagination
  - FUNC-006: Error handling
  - FUNC-007: JSON output
  - FUNC-008: Validation
  - NFUNC-001: <30s fetch
  - NFUNC-002: Zero concurrency
  - NFUNC-003: UTC ISO8601
```

---

## Phase Goal

Fetch papers from arXiv API with CLI foundation and strict rate limiting; enable reproducible daily searches without API errors or data loss.

---

## Success Criteria

1. ✓ User runs `arxiv-digest search --query "machine learning" --days 7 --max 10` and fetches papers error-free in < 30 seconds
2. ✓ CLI handles pagination correctly; fetching 100+ papers from a high-volume category produces no data loss
3. ✓ Zero 429 rate limit errors over 50 consecutive API calls; backoff is smooth and transparent
4. ✓ All dates stored in ISO8601 UTC format
5. ✓ Withdrawn papers correctly identified and marked or skipped
6. ✓ JSON schema is valid and matches Paper dataclass
7. ✓ Terminal output shows paper count, elapsed time, and warnings

---

## Tech Stack

- **Language:** Python 3.11+
- **Package Manager:** uv (fast, Astral)
- **CLI Framework:** Click 8.x+
- **HTTP:** aiohttp (async)
- **Rate Limiting:** asyncio.Semaphore + forced delays
- **Logging:** structlog
- **Data:** dataclasses + json
- **Testing:** pytest + pytest-asyncio

---

## Tasks

### Task 1.1: Project Scaffolding & Dependencies

**Objective:** Initialize Python project with pyproject.toml and all dependencies.

**Wave:** 1

**Acceptance Criteria:**
- `pyproject.toml` contains: click>=8.0, aiohttp>=3.9, structlog>=23.0, yagmail>=0.15
- `src/` directory structure created
- `pip install -e .` installs package successfully
- `arxiv-digest --help` displays CLI help

**Action:**
```bash
# Initialize uv project
uv init --name arxiv-digest

# Add dependencies
uv add click aiohttp structlog yagmail

# Add dev dependencies
uv add --dev pytest pytest-asyncio

# Install for development
uv sync
```

Or use `pyproject.toml` directly:
```toml
[project]
name = "arxiv-digest"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "click>=8.0",
    "aiohttp>=3.9",
    "structlog>=23.0",
    "yagmail>=0.15",
]

[project.scripts]
arxiv-digest = "src.cli:main"

[tool.uv]
dev-dependencies = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
]
```

Create directory structure:
```
src/
├── __init__.py
├── cli.py          # Click CLI entry point
├── arxiv/
│   ├── __init__.py
│   ├── client.py   # aiohttp client with rate limiting
│   └── parser.py   # Atom XML parser
├── types/
│   ├── __init__.py
│   └── paper.py    # Paper dataclass
└── config.py       # Environment/config loading
```

---

### Task 1.2: CLI Foundation with Click

**Objective:** Build CLI scaffold with `search` command, argument parsing, and help output.

**Wave:** 1

**Acceptance Criteria:**
- `arxiv-digest search --help` displays: --query, --days, --max, --output
- Missing `--query` triggers error "Missing option '--query'"
- Invalid `--max` (non-numeric) throws "Invalid value for '--max'"
- `arxiv-digest --version` shows "0.1.0"

**Action:**
```python
# src/cli.py
import click
import asyncio
import structlog
from src.arxiv.client import ArxivClient
from src.arxiv.parser import ArxivParser
from src.types.paper import Paper

logger = structlog.get_logger()


@click.group()
@click.version_option(version="0.1.0")
def main():
    """arXiv Paper Digest - Fetch and summarize academic papers."""
    pass


@main.command()
@click.option("-q", "--query", required=True, help="Search query (e.g., 'machine learning')")
@click.option("-d", "--days", default=7, type=int, help="Days back to search (default: 7)")
@click.option("-m", "--max", default=10, type=int, help="Maximum papers to fetch (default: 10)")
@click.option("-o", "--output", type=click.Path(), help="Save JSON output to file")
def search(query: str, days: int, max: int, output: str | None):
    """Search arXiv for papers."""
    asyncio.run(search_papers(query, days, max, output))


async def search_papers(query: str, days: int, max: int, output: str | None):
    """Execute arXiv search."""
    import time
    start_time = time.time()
    
    client = ArxivClient()
    
    try:
        xml_response = await client.search(query, max_results=max)
        papers = ArxivParser.parse(xml_response)
        elapsed = time.time() - start_time
        
        # Format output
        print(f"\nFetched {len(papers)} papers in {elapsed:.1f} seconds\n")
        
        for paper in papers:
            status = "[WITHDRAWN] " if paper.is_withdrawn else ""
            print(f"  • {status}{paper.title}")
            print(f"    {', '.join(paper.authors[:2])}")
            print(f"    {paper.submitted_date[:10]} | {paper.url}\n")
        
        if output:
            import json
            with open(output, "w", encoding="utf-8") as f:
                json.dump([p.to_dict() for p in papers], f, indent=2, ensure_ascii=False)
            print(f"Saved to {output}")
            
    except Exception as e:
        logger.error("search_failed", error=str(e))
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
```

---

### Task 1.3: arXiv API Client with Rate Limiting

**Objective:** Implement async HTTP client with asyncio.Semaphore rate limiting (1 concurrent, 3s delay).

**Wave:** 1

**Acceptance Criteria:**
- `ArxivClient.search()` returns XML string
- asyncio.Semaphore enforces concurrency=1
- 3-second delay enforced between requests (measured)
- 429 response triggers exponential backoff: 2s → 4s → 8s (max 60s)
- Circuit breaker: 5 consecutive 429s opens circuit for 5 minutes

**Action:**
```python
# src/arxiv/client.py
import asyncio
import time
from dataclasses import dataclass
import structlog

logger = structlog.get_logger()

ARXIV_API = "https://export.arxiv.org/api/query"
REQUEST_DELAY = 3.0  # seconds between requests


@dataclass
class ArxivClient:
    """Async arXiv API client with rate limiting."""
    
    concurrency: int = 1
    delay_seconds: float = REQUEST_DELAY
    
    def __post_init__(self):
        self._semaphore = asyncio.Semaphore(self.concurrency)
        self._failure_count = 0
        self._circuit_open_until = 0.0
        self._last_request_time = 0.0
    
    async def search(
        self,
        query: str,
        max_results: int = 10,
        start: int = 0,
    ) -> str:
        """Search arXiv API with rate limiting."""
        if time.time() < self._circuit_open_until:
            raise RuntimeError(
                f"Circuit breaker open. Retry after {int(self._circuit_open_until - time.time())}s"
            )
        
        async with self._semaphore:
            # Enforce minimum delay between requests
            await self._enforce_delay()
            
            return await self._fetch_with_retry(query, max_results, start)
    
    async def _enforce_delay(self):
        """Ensure minimum delay between API requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.delay_seconds:
            await asyncio.sleep(self.delay_seconds - elapsed)
        self._last_request_time = time.time()
    
    async def _fetch_with_retry(
        self,
        query: str,
        max_results: int,
        start: int,
        attempt: int = 0,
        max_attempts: int = 5,
    ) -> str:
        """Fetch with exponential backoff on 429."""
        import aiohttp
        
        url = f"{ARXIV_API}?search_query={query}&start={start}&max_results={max_results}&sortBy=submittedDate&sortOrder=descending"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status == 429:
                        return await self._handle_rate_limit(query, max_results, start, attempt)
                    
                    if resp.status != 200:
                        raise RuntimeError(f"HTTP {resp.status}: {await resp.text()}")
                    
                    self._failure_count = 0
                    return await resp.text()
                    
        except aiohttp.ClientError as e:
            logger.error("fetch_error", attempt=attempt, error=str(e))
            raise
    
    async def _handle_rate_limit(self, query, max_results, start, attempt):
        """Handle 429 with exponential backoff."""
        self._failure_count += 1
        
        if self._failure_count >= 5:
            self._circuit_open_until = time.time() + 300
            logger.error("circuit_breaker_opened")
            raise RuntimeError("Too many rate limit errors. Circuit breaker activated.")
        
        delay = min(2 ** attempt + asyncio.get_event_loop().time() % 1, 60)
        logger.warning("rate_limited", attempt=attempt + 1, retry_after=delay)
        await asyncio.sleep(delay)
        
        return await self._fetch_with_retry(query, max_results, start, attempt + 1)
    
    async def search_all(self, query: str, max_results: int = 10) -> list[str]:
        """Fetch all results, handling pagination automatically."""
        all_xml = []
        page_size = min(2000, max_results)
        start = 0
        
        while len(all_xml) < max_results:
            remaining = max_results - len(all_xml)
            current_page = min(page_size, remaining)
            
            xml = await self.search(query, max_results=current_page, start=start)
            all_xml.append(xml)
            
            # Check if more results available
            if "total_results" in xml:
                # arXiv returns all results in single response for small queries
                break
            
            start += page_size
            
            if current_page < page_size:
                break
        
        return all_xml
```

---

### Task 1.4: arXiv XML Parser & Paper Model

**Objective:** Parse Atom XML response into Paper dataclasses with metadata validation.

**Wave:** 1

**Acceptance Criteria:**
- `ArxivParser.parse(xml_string)` returns `list[Paper]`
- Paper dataclass has: id, title, authors, abstract, submitted_date (ISO8601 UTC), url, is_withdrawn, version
- Withdrawn papers detected (presence of "WITHDRAWN" in entry)
- Special characters (UTF-8) preserved
- Empty results return `[]`

**Action:**
```python
# src/types/paper.py
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Paper:
    """Represents an arXiv paper."""
    
    id: str                      # e.g., "2404.12345"
    title: str
    authors: list[str]
    abstract: str
    submitted_date: str          # ISO8601 UTC
    url: str
    is_withdrawn: bool = False
    version: int = 1
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "submitted_date": self.submitted_date,
            "url": self.url,
            "is_withdrawn": self.is_withdrawn,
            "version": self.version,
        }


# src/arxiv/parser.py
import re
from src.types.paper import Paper


class ArxivParser:
    """Parse arXiv Atom XML responses."""
    
    ENTRY_PATTERN = re.compile(r"<entry>(.*?)</entry>", re.DOTALL)
    TITLE_PATTERN = re.compile(r"<title[^>]*>(.*?)</title>", re.DOTALL)
    SUMMARY_PATTERN = re.compile(r"<summary[^>]*>(.*?)</summary>", re.DOTALL)
    ID_PATTERN = re.compile(r"<id>.*?/abs/([^<]+)</id>")
    PUBLISHED_PATTERN = re.compile(r"<published>([^<]+)</published>")
    AUTHOR_PATTERN = re.compile(r"<author>.*?<name>([^<]+)</name>", re.DOTALL)
    WITHDRAWN_PATTERN = re.compile(r"WITHDRAWN", re.IGNORECASE)
    
    @classmethod
    def parse(cls, xml_string: str) -> list[Paper]:
        """Parse XML string into Paper objects."""
        papers = []
        
        for entry_match in cls.ENTRY_PATTERN.finditer(xml_string):
            entry = entry_match.group(1)
            
            try:
                paper = cls._parse_entry(entry)
                if paper:
                    papers.append(paper)
            except Exception as e:
                import structlog
                structlog.get_logger().warning("parse_entry_failed", error=str(e))
        
        return papers
    
    @classmethod
    def _parse_entry(cls, entry: str) -> Paper | None:
        """Parse single entry into Paper object."""
        # Extract ID
        id_match = cls.ID_PATTERN.search(entry)
        if not id_match:
            return None
        raw_id = id_match.group(1)
        
        # Determine version from ID
        version = 1
        if "v" in raw_id:
            parts = raw_id.split("v")
            raw_id = parts[0]
            try:
                version = int(parts[-1])
            except ValueError:
                pass
        
        # Extract title (clean whitespace)
        title = cls._clean_text(cls.TITLE_PATTERN.search(entry))
        
        # Extract abstract
        abstract = cls._clean_text(cls.SUMMARY_PATTERN.search(entry))
        
        # Extract authors
        authors = cls.AUTHOR_PATTERN.findall(entry)
        
        # Extract submitted date
        submitted_date = cls.PUBLISHED_PATTERN.search(entry).group(1)
        
        # Check withdrawn status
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
        """Extract and clean text from regex match."""
        if not match:
            return ""
        text = match.group(1)
        # Normalize whitespace
        return " ".join(text.split())
```

---

### Task 1.5: Pagination & Validation

**Objective:** Handle pagination for 100+ result sets; validate result count matches fetched count.

**Wave:** 2

**Acceptance Criteria:**
- Query with >2000 results triggers pagination loop
- 100+ papers fetched without data loss
- Validation: fetched_count matches expected or warning logged
- Pagination respects 3-second delays

**Action:**
Update `src/arxiv/client.py` search_all method:
```python
async def search_all_paginated(self, query: str, max_results: int = 10) -> list[Paper]:
    """Fetch all papers, handling pagination for large result sets."""
    all_papers = []
    page_size = 2000  # arXiv max per request
    start = 0
    
    while len(all_papers) < max_results:
        remaining = max_results - len(all_papers)
        current_page = min(page_size, remaining)
        
        xml = await self.search(query, max_results=current_page, start=start)
        papers = ArxivParser.parse(xml)
        
        if not papers:
            break  # EOF
        
        all_papers.extend(papers)
        
        if len(papers) < current_page:
            break  # Got fewer than requested = EOF
        
        start += page_size
    
    return all_papers[:max_results]
```

---

### Task 1.6: Integration Testing

**Objective:** End-to-end test of Phase 1 CLI.

**Wave:** 2

**Acceptance Criteria:**
- `pip install -e .` succeeds
- `arxiv-digest search --query "machine learning" --max 5` outputs papers
- JSON export works: `--output /tmp/papers.json`
- No crashes or unhandled exceptions

**Action:**
```bash
# Test basic search
arxiv-digest search --query "machine learning" --max 3

# Test help
arxiv-digest --help
arxiv-digest search --help

# Test JSON export
arxiv-digest search --query "deep learning" --max 2 --output /tmp/test.json
cat /tmp/test.json | python -m json.tool
```

---

## Verification Checklist

- [ ] `uv sync` succeeds
- [ ] `uv run arxiv-digest --help` displays CLI
- [ ] Rate limiting enforced (3s between requests)
- [ ] 50 API calls complete without 429 errors
- [ ] Pagination handles 100+ results
- [ ] JSON export valid
- [ ] Withdrawn papers marked

---

**Plan created:** 2026-04-05  
**Estimated:** 4-6 hours  
**Next:** Execute plan, then Phase 2
