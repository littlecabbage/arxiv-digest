# Phase 2: LLM Summarization - Context

**Gathered:** 2026-04-05
**Status:** Ready for planning

<domain>
## Phase Boundary

Integrate LLM to generate 1-2 sentence summaries for arXiv papers. Output is a Markdown digest file with cost tracking. Email delivery is Phase 3.
</domain>

<decisions>
## Implementation Decisions

### LLM Configuration
- **D-01:** Support OpenAI-compatible API format (baseurl + api_key)
- **D-02:** Configure via .env file:
  ```
  LLM_BASE_URL=https://api.openai.com/v1
  LLM_API_KEY=sk-...
  LLM_MODEL=gpt-4o-mini
  ```
- **D-03:** Default to Haiku or equivalent fast/cheap model

### Summary Style
- **D-04:** Concise 1-2 sentences per paper
- **D-05:** Focus on: core contribution, key innovation, why it matters

### Fallback Strategy
- **D-06:** If LLM fails, display original arXiv abstract instead
- **D-07:** Do NOT skip the paper; include with original abstract

### Metadata Validation
- **D-08:** Fuzzy match author names (LLM output vs arXiv metadata)
- **D-09:** Lock submission_date from arXiv (never from LLM)
- **D-10:** Flag confidence scores for manual review

### Cost Tracking
- **D-11:** Display tokens used per paper
- **D-12:** Display estimated cost per paper and total
- **D-13:** Reject if cost exceeds budget (per-paper max $0.01)

</decisions>

<specifics>
## Specific Ideas

- "Use OpenAI-compatible format for flexibility"
- "支持 baseurl + api 的配置方式"

</specifics>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

- `.planning/ROADMAP.md` § Phase 2 — Full requirements and success criteria
- `.planning/REQUIREMENTS.md` — Requirements (FUNC-009 through FUNC-015, NFUNC-004 through NFUNC-007)
- `src/cli.py` — Existing CLI pattern to follow
- `src/arxiv/client.py` — Existing arXiv client pattern

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/cli.py`: Click-based CLI with async commands — follow same pattern for `digest` subcommand
- `src/arxiv/client.py`: ArxivClient class with rate limiting — reuse for fetching papers

### Established Patterns
- Async/await throughout
- Structured logging with structlog
- Error handling with graceful degradation

### Integration Points
- New `digest` command in CLI
- Reuse ArxivClient for paper fetching
- Output to Markdown file (extend existing --output pattern)

</code_context>

<deferred>
## Deferred Ideas

- Multi-provider LLM support (Phase 4+)
- Category-specific prompts (Phase 4)
- Scheduled delivery (Phase 4+)

</deferred>
