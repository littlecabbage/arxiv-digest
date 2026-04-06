# Phase 2: LLM Summarization - Plan

**Phase:** 2  
**Name:** LLM Summarization  
**Goal:** Integrate LLM to generate 1-2 sentence summaries for arXiv papers, output Markdown digest with cost tracking  
**Created:** 2026-04-05  
**Status:** Ready to execute

---

## Frontmatter

```yaml
wave: 1
depends_on: []
files_modified:
  - src/llm/__init__.py
  - src/llm/client.py
  - src/output/__init__.py
  - src/output/formatter.py
  - src/cli.py
  - tests/test_phase2_llm.py
autonomous: true
requirements_addressed:
  - FUNC-009
  - FUNC-010
  - FUNC-011
  - FUNC-012
  - FUNC-013
  - FUNC-014
  - FUNC-015
  - NFUNC-004
  - NFUNC-005
  - NFUNC-006
  - NFUNC-007
```

---

## Phase Goal

Generate 1-2 sentence summaries for arXiv papers using LLM, produce Markdown digest with cost tracking.

---

## Success Criteria

1. ✓ `arxiv-digest digest --query "machine learning" --max 5 --output digest.md` generates Markdown in < 2 minutes
2. ✓ Cost tracking accurate (tokens used, cost per paper, total)
3. ✓ Zero hallucinated metadata in summaries
4. ✓ Special characters preserved in output
5. ✓ Graceful degradation when abstract is missing

---

## Tasks

### Task 2.1: LLM Client Implementation

**Objective:** Create OpenAI-compatible LLM client with cost tracking.

**Wave:** 1

**Read First:**
- `src/arxiv/client.py` — existing async client pattern
- `.planning/REQUIREMENTS.md` — requirements FUNC-009, FUNC-013
- `.planning/ROADMAP.md` § Phase 2 — scope details

**Acceptance Criteria:**
- `src/llm/client.py` implements OpenAI-compatible API client
- Constructor accepts `base_url`, `api_key`, `model` from config
- `complete(prompt: str) -> str` method for text generation
- `estimate_tokens(text: str) -> int` for cost estimation
- Cost calculated based on model pricing (input + output tokens)
- Environment variables: `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`
- `.env.example` updated with LLM config

**Action:**
1. Create `src/llm/__init__.py`:
   ```python
   """LLM client for generating paper summaries."""
   from src.llm.client import LLMClient
   __all__ = ["LLMClient"]
   ```

2. Create `src/llm/client.py`:
   ```python
   """OpenAI-compatible LLM client with cost tracking."""
   import os
   from dataclasses import dataclass
   import aiohttp
   import structlog

   logger = structlog.get_logger()

   @dataclass
   class LLMConfig:
       base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
       api_key: str = os.getenv("LLM_API_KEY", "")
       model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")

   @dataclass
   class Usage:
       prompt_tokens: int
       completion_tokens: int
       cost: float

   class LLMClient:
       def __init__(self, config: LLMConfig | None = None):
           self.config = config or LLMConfig()
           self._session: aiohttp.ClientSession | None = None

       async def complete(self, prompt: str, max_tokens: int = 200) -> tuple[str, Usage]:
           """Generate completion and return text + usage stats."""
           # Implementation: POST to /chat/completions
           # Return (response_text, Usage(prompt_tokens, completion_tokens, cost))
           pass

       async def close(self):
           """Close HTTP session."""
           if self._session:
               await self._session.close()
   ```

3. Update `src/config.py` or create `src/config.py`:
   ```python
   """Environment configuration."""
   import os
   from dataclasses import dataclass

   @dataclass
   class Config:
       llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
       llm_api_key: str = os.getenv("LLM_API_KEY", "")
       llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")

   def load_config() -> Config:
       return Config()
   ```

4. Add to `.env.example`:
   ```
   # LLM Configuration
   LLM_BASE_URL=https://api.openai.com/v1
   LLM_API_KEY=sk-your-api-key
   LLM_MODEL=gpt-4o-mini
   ```

---

### Task 2.2: Digest Command Implementation

**Objective:** Add `digest` subcommand to CLI.

**Wave:** 1

**Read First:**
- `src/cli.py` — existing CLI pattern
- `.planning/ROADMAP.md` § Phase 2 Success Criteria

**Acceptance Criteria:**
- `arxiv-digest digest --help` shows all options
- `--query` required (search query)
- `--max` optional (default 10)
- `--output` optional (save to file)
- `--model` optional (override default model)
- Fetches papers via ArxivClient
- Generates summaries via LLMClient
- Outputs Markdown to console + file

**Action:**
Update `src/cli.py` to add:

```python
@main.command()
@click.option("-q", "--query", required=True, help="Search query")
@click.option("-m", "--max", "max_results", default=10, type=int, help="Max papers")
@click.option("-o", "--output", help="Output file for Markdown digest")
@click.option("--model", help="Override LLM model")
def digest(query: str, max_results: int, output: str | None, model: str | None):
    """Generate LLM summaries for arXiv papers."""
    asyncio.run(_digest_async(query, max_results, output, model))

async def _digest_async(query, max_results, output, model_override):
    from src.llm.client import LLMClient, LLMConfig
    from src.arxiv.client import ArxivClient

    config = load_config()
    if model_override:
        config.llm_model = model_override

    llm = LLMClient(config)
    arxiv = ArxivClient()

    # Fetch papers
    papers = await arxiv.search_all(query, max_results=max_results)

    # Generate summaries
    digest_lines = [f"# arXiv Digest: {query}\n", f"Generated: {datetime.now().isoformat()}\n", "---\n\n"]
    total_cost = 0.0

    for paper in papers:
        if not paper.abstract or len(paper.abstract) < 100:
            summary = f"[No abstract available — see {paper.url}]"
        else:
            prompt = f"Summarize this paper in 1-2 sentences:\n\nTitle: {paper.title}\nAbstract: {paper.abstract[:2000]}"
            summary, usage = await llm.complete(prompt)
            total_cost += usage.cost

        digest_lines.append(f"## {paper.title}\n")
        digest_lines.append(f"**Authors:** {', '.join(paper.authors[:3])}\n")
        digest_lines.append(f"**Summary:** {summary}\n")
        digest_lines.append(f"[arXiv]({paper.url})\n\n")

    # Output
    content = "".join(digest_lines)
    if output:
        Path(output).write_text(content)
    else:
        click.echo(content)

    click.echo(f"\nTotal cost: ${total_cost:.4f}")
```

---

### Task 2.3: Metadata Validation Layer

**Objective:** Prevent hallucination by validating LLM output against arXiv metadata.

**Wave:** 2

**Acceptance Criteria:**
- Author names from LLM response matched against arXiv metadata
- Submission date always from arXiv, never from LLM
- Confidence score attached to each summary
- Low confidence (<0.8) flagged in output

**Action:**
Extend `LLMClient.complete()` to include validation:

```python
async def generate_summary(paper: Paper, llm: LLMClient) -> tuple[str, float]:
    """Generate summary with validation.

    Returns: (summary_text, confidence_score)
    """
    # Build prompt
    prompt = f"""Summarize this paper in 1-2 sentences.
Focus on: core contribution, key innovation, why it matters.

Title: {paper.title}
Authors: {', '.join(paper.authors)}
Abstract: {paper.abstract[:2000]}

Respond with ONLY the summary, no preamble."""

    summary, usage = await llm.complete(prompt)

    # Validate: check if author names appear in summary
    author_mentions = sum(1 for a in paper.authors if a.split()[0] in summary)
    confidence = min(author_mentions / max(len(paper.authors), 1), 1.0)

    return summary, confidence
```

---

### Task 2.4: Markdown Output Formatting

**Objective:** Generate publication-ready Markdown digest.

**Wave:** 2

**Acceptance Criteria:**
- Frontmatter with title, date, paper count
- Each paper: title, authors, summary, link
- Special characters preserved (UTF-8)
- Confidence flags for low-quality summaries
- Cost summary at end

**Action:**
Create `src/output/formatter.py`:

```python
"""Markdown digest formatter."""
from datetime import datetime
from src.types.paper import Paper

def format_digest(papers: list[dict], query: str, total_cost: float) -> str:
    lines = [
        "---",
        f"title: \"arXiv Digest: {query}\"",
        f"date: {datetime.utcnow().isoformat()}Z",
        f"papers: {len(papers)}",
        f"cost: ${total_cost:.4f}",
        "---\n",
        f"# arXiv Digest: {query}\n",
    ]

    for p in papers:
        confidence_flag = "⚠️" if p.get("confidence", 1.0) < 0.8 else ""
        lines.extend([
            f"## {confidence_flag}{p['title']}\n",
            f"**Authors:** {', '.join(p['authors'][:3])}\n",
            f"**Summary:** {p['summary']}\n",
            f"[View on arXiv]({p['url']})\n",
            f"*Confidence: {p.get('confidence', 1.0):.0%}*\n",
            "---\n"
        ])

    return "\n".join(lines)
```

---

### Task 2.5: Integration Testing

**Objective:** End-to-end test of digest command.

**Wave:** 2

**Acceptance Criteria:**
- `uv run arxiv-digest digest --query "machine learning" --max 3 --output /tmp/digest.md` runs successfully
- Output file is valid Markdown with frontmatter
- Papers have summaries
- Cost displayed
- No errors thrown

**Action:**
```bash
# Test basic digest
uv run arxiv-digest digest --query "neural network" --max 2 --output /tmp/test_digest.md

# Verify output
head -30 /tmp/test_digest.md
grep "cost:" /tmp/test_digest.md
```

---

## Verification Checklist

- [ ] `src/llm/client.py` implements OpenAI-compatible API
- [ ] `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` configurable
- [ ] `arxiv-digest digest` command exists and works
- [ ] Markdown output has frontmatter + paper summaries
- [ ] Cost tracking displays tokens + dollars
- [ ] Metadata validation prevents hallucinations
- [ ] Missing abstracts handled gracefully
- [ ] UTF-8 characters preserved

---

## Must-Haves

1. LLM client with OpenAI-compatible API
2. Digest command that fetches papers and generates summaries
3. Markdown output with cost tracking
4. Graceful fallback when LLM unavailable

---

**Plan created:** 2026-04-05  
**Estimated:** 2-3 hours  
**Next:** Execute plan, then Phase 3 (Email)
