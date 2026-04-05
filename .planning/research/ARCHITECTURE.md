# Architecture Patterns: arXiv Paper Digest Tool

**Domain:** CLI tool for arXiv data fetching + LLM-driven summarization + file output
**Researched:** 2026-04-05
**Overall Confidence:** MEDIUM

## Recommended Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLI Interface Layer                      │
│                  (Command dispatch, arg parsing)                │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Orchestration Layer                          │
│   (State machine, request pipeline, error handling, retries)   │
└──────────┬──────────────────┬──────────────────┬────────────────┘
           │                  │                  │
      ┌────▼─────┐  ┌────────▼────────┐  ┌─────▼──────┐
      │   Fetch   │  │   LLM Service   │  │   Output   │
      │ Component │  │   Component     │  │ Component  │
      └────┬─────┘  └────────┬────────┘  └─────┬──────┘
           │                 │                  │
    ┌──────▼─────┐  ┌───────▼──────┐  ┌───────▼────────┐
    │  arXiv API │  │ LLM Provider  │  │ File/Email     │
    │   Cache    │  │ (Claude, etc) │  │  Templates     │
    └────────────┘  └───────────────┘  └────────────────┘
```

## Component Boundaries

### 1. CLI Interface Layer
**Responsibility:** Parse user input, dispatch to orchestrator, handle user-facing output

**Communicates with:** Orchestration layer only

**Design patterns:**
- Command dispatcher pattern: Register commands (digest, fetch, list, config) with handlers
- Argument parser: Use standard CLI library (Node.js: yargs/commander, Python: click/typer)
- Exit codes: 0 = success, 1 = CLI error, 2 = application error

**Key interfaces:**
```
cli.command('digest')
  .option('--query <string>')
  .option('--output <path>')
  .action((options) => orchestrator.digest(options))
```

### 2. Orchestration/State Machine Layer
**Responsibility:** Manage request flow, error recovery, retry logic, state persistence between runs

**Communicates with:** CLI layer, Fetch, LLM Service, Output components

**Design patterns:**
- State machine: Tracks request lifecycle (queued → fetching → processing → rendering → complete)
- Checkpoint/resume: Persist state after each major phase to recover from failures
- Error classification: Distinguishes retry-able vs fail-fast errors

**Error boundaries:**
- Retry-able: API rate limits (429), network timeouts, transient 5xx
- Fail-fast: Invalid credentials, malformed queries, quota exhausted
- Circuit breaker: Track consecutive failures; if >5 failures in 60s, open circuit for 5min

**State persistence (local only):**
- SQLite or JSON file: store completed fetches, processed papers, pending LLM calls
- Why SQLite: Queryable without loading into memory; survives CLI crashes
- Location: `~/.cache/arxiv-digest/` or project `.state/`
- Lifetime: Cleared after successful completion, kept on failure for retry

### 3. Fetch Component
**Responsibility:** Retrieve papers from arXiv API, validate responses, manage cache

**Communicates with:** Orchestration layer, arXiv API, local cache

**API interaction patterns:**
- HTTP client library with built-in timeout (30s default)
- Graceful degradation: Cache hit? Use cached; API down? Use stale cache + warn
- Rate limiting: arXiv has loose limits (~1 req/sec informally); add 0.5-1s delay between requests

**Rate limit strategy:**
- Client-side: Track request timestamps, queue requests with delay
- Exponential backoff: On 429, wait 2s, then 4s, 8s, max 60s
- Add jitter: Wait time = base * 2^attempt + random(0, 1s)
- Detect API outages: If >3 consecutive 5xx in 10s, fail-fast instead of retry

**Cache structure:**
```
{
  query: "LLM agents",
  papers: [
    { id, title, authors, published, abstract, fetched_at },
    ...
  ],
  expires_at: timestamp (48h)
}
```

**Error handling:**
- Network timeout → Retry up to 3x with backoff
- Invalid query → Fail immediately, no retry
- Partial results → Continue with what's available

### 4. LLM Service Component
**Responsibility:** Call LLM API for summarization, manage tokens/quotas, handle streaming

**Communicates with:** Orchestration layer, LLM provider API

**Batching strategy:**
- Single requests (not batch): Simpler, immediate feedback, better for CLI
- Stream responses: Print digest line-by-line as it arrives (better UX)
- Token budgeting: Track cumulative tokens; if approaching limit, queue for later

**Resilience patterns (2026 best practices):**

**Layer 1: Exponential Backoff**
- Start: 1s, double each retry, add 0-1s jitter
- Max attempts: 5
- Catches: Transient 429 (rate limit), 503 (service unavailable), timeouts

**Layer 2: Fallback Models**
- Try primary model (e.g., Claude 3.5 Sonnet)
- If fails with context limit: Switch to smaller context model
- If fails with quota: Switch to fallback model (GPT-4o or open source)
- If all fail: Graceful degradation → extract raw abstract, skip summary

**Layer 3: Circuit Breaker**
- Track failure rate per provider
- If >50% of last 10 requests failed in 60s: Open circuit
- Circuit state: Reject new requests for 5min, then half-open (test request)
- Benefit: Prevents cascading failures

**Error classification (based on OpenAI/Anthropic standards):**
```
temp_errors = [429, 500, 502, 503, 504]  # Retry with backoff
perm_errors = [400, 401, 403, 429_quota]  # Fail immediately
context_errors = [400_context_length]     # Switch to smaller model
```

**Prompt handling:**
- Normalize: Remove HTML/XML, truncate to 8k tokens for context
- Streaming: Yield results as they arrive (better perceived latency)
- Caching: Store digest results by (paper_id, model) tuple for 7 days

### 5. Output/Rendering Component
**Responsibility:** Format digests as markdown, render to file/email, manage templates

**Communicates with:** Orchestration layer, file system, email service

**Output formats:**
- Markdown: Default; structured with frontmatter (title, date, query)
- Email: Template-based HTML; inline with attachments
- JSON: Machine-readable summary for downstream tools

**Template structure (recommended):**
```markdown
---
title: "Weekly arXiv Digest: {{ query }}"
date: {{ generated_at }}
count: {{ paper_count }}
---

## Summary
{{ digest_summary }}

## Papers
{{ #papers }}
- [{{ title }}]({{ url }}) by {{ authors }}
  - {{ summary }}
{{ /papers }}
```

**Rendering engine:**
- Use lightweight templating (Handlebars, Nunjucks, Jinja2)
- Pre-compile templates for performance
- Error handling: Missing fields → use defaults, render partial result

**File output:**
- Path: `./digests/{{ date }}-{{ query_slug }}.md`
- Permissions: 644 (readable by user, group, others)
- Overwrite existing: Ask user or use --force flag

**Email integration:**
- Separate component, invoked by orchestrator
- SMTP client with retry (same backoff as LLM)
- Template: Pre-render markdown to HTML, include plaintext fallback

## Data Flow

### Sequential Flow (Per Request)
```
User Input
  ↓
CLI parses args
  ↓
Orchestrator: Create request state, save to sqlite
  ↓
Fetch: Query arXiv API (or cache if hit)
  ↓
Orchestrator: Checkpoint (papers fetched)
  ↓
LLM Service: Stream digest for each paper
  ↓
Orchestrator: Checkpoint (LLM calls complete)
  ↓
Output: Render markdown file
  ↓
Orchestrator: Mark request complete, cleanup state
  ↓
CLI: Print success message, exit 0
```

### Async/Concurrent Considerations
**Single-threaded async is sufficient:**
- Bottleneck: API rate limits (human-readable pace anyway)
- No need for multiprocessing; use async I/O (Node: Promise/await, Python: asyncio)
- Benefits: Simpler state management, no threading bugs, single event loop

**Concurrency point:** LLM calls per paper
```
arXiv API (rate limited, serial) → Queue of papers
                                     ↓
                          Parallel LLM calls (5-10 concurrent)
                                     ↓
                          Async output rendering
```

**Max concurrency:** 5-10 LLM calls in flight (based on quota, network limits)

## Suggested Build Order (Dependencies)

### Phase 1: Foundation
1. **CLI Interface** (no dependencies)
   - Command structure, argument parsing, exit codes
   - Simple: just print "OK" to test

2. **Orchestration Layer** (depends on: CLI)
   - State machine, sqlite schema, checkpoint/resume logic
   - Test: Run request, kill process, resume

### Phase 2: Data Retrieval
3. **Fetch Component** (depends on: Orchestration)
   - HTTP client, arXiv query builder, cache storage
   - Test: Query 10 papers, check cache hit on second run

4. **Rate Limiter** (depends on: Fetch)
   - Delay queue, exponential backoff, circuit breaker
   - Test: Simulate 429, verify backoff behavior

### Phase 3: LLM Integration
5. **LLM Service Component** (depends on: Orchestration, Rate Limiter)
   - Provider API client, error classification, fallback logic
   - Test: Digest 3 papers, verify streaming, handle errors

6. **Streaming Handler** (depends on: LLM Service)
   - Print tokens as they arrive, buffer complete summaries
   - Test: Verify latency, user can see progress

### Phase 4: Output
7. **Output/Rendering Component** (depends on: Orchestration)
   - Template engine, markdown generation, file I/O
   - Test: Render 10 digests, check formatting

8. **Email Integration** (depends on: Output)
   - SMTP client, HTML rendering, retry logic
   - Test: Send test email, verify formatting

### Phase 5: Polish & Observability
9. **Logging & Monitoring** (depends on: all)
   - Structured logs (JSON), duration tracking, error metrics
   - Test: Run end-to-end, verify logs capture all phases

10. **Configuration Management** (depends on: Orchestration)
    - Config file (YAML), environment variables, defaults
    - Test: Override via config, env var, CLI arg

## Component Interactions: Detailed

### Fetch → Orchestration
```typescript
// Orchestration calls Fetch
const papers = await fetcher.query(params);
// Returns: Promise<Paper[]>
//   or throws: FetchError { code, retryable, message }

// Orchestration handles errors
try {
  papers = await fetcher.query(...)
} catch (err) {
  if (err.retryable) {
    // Checkpoint state, will retry on next run
    await state.save({ phase: 'fetching', error: err })
  } else {
    // Fail fast
    throw err
  }
}
```

### Orchestration → LLM Service
```typescript
// Orchestration iterates papers, calls LLM
for (const paper of papers) {
  const digest = await llm.digest(paper, options);
  // digest is a stream, not a string
  // Returns: AsyncIterable<string> (tokens as they arrive)
  
  // Render as tokens arrive
  for await (const chunk of digest) {
    process.stdout.write(chunk)
    state.buffer(chunk)  // Buffer for file output
  }
  
  state.checkpoint()  // Save after each paper
}
```

### LLM Service → Orchestration (Error Handling)
```typescript
// LLM Service throws classified errors
class LLMError extends Error {
  code: 'rate_limit' | 'context_limit' | 'quota' | 'model_error'
  retryable: boolean
  fallbackStrategy: 'retry' | 'smaller_model' | 'fallback_provider' | 'fail'
}

// Orchestration catches and routes
try {
  digest = await llm.digest(paper)
} catch (err) {
  if (err.code === 'context_limit') {
    // Try smaller model, or skip
    digest = await llm.digest(paper, { model: 'smaller' })
  } else if (err.code === 'rate_limit') {
    // Wait and retry
    await wait(10000)
    digest = await llm.digest(paper)
  } else {
    // Fail
    throw err
  }
}
```

### Output → File System
```typescript
// Output component writes async
await output.render({
  template: 'digest',
  data: { papers, digest_summary, date },
  output_path: './digests/2026-04-05-llm-agents.md'
})

// On error, fail gracefully
try {
  await output.render(...)
} catch (err) {
  if (err.code === 'permission_denied') {
    // Create dir or fail
    await fs.mkdir(path.dirname(output_path), { recursive: true })
    await output.render(...)
  }
  // Other errors: rethrow
}
```

## Scalability Considerations

### Local Single-User (MVP, Phase 1-2)
| Concern | Approach | Limits |
|---------|----------|--------|
| Papers per query | In-memory array, cache to SQLite | 1000 papers/query; 100 MB cache |
| LLM concurrency | 5 concurrent calls | 50k tokens/min (Claude standard tier) |
| State size | SQLite, auto-vacuum | 1 GB per local DB |
| Performance | Async I/O, no threads | Network/API bound, not CPU |

**Why it works:** arXiv queries typically return 10-100 papers; digest time is API-bound, not computation-bound.

### Small Team (100s of users, Phase 5+)
| Concern | Upgrade | Notes |
|---------|---------|-------|
| Cache | Shared Redis or database | SQLite → PostgreSQL w/ query caching |
| LLM calls | Batch/queue service | Local queuing → async job queue (Bull, Celery) |
| State | Distributed state machine | SQLite → PostgreSQL + event log |
| Credentials | Secrets manager | .env → HashiCorp Vault or AWS Secrets |
| Monitoring | Telemetry backend | Console logs → Datadog, New Relic |

**Migration point:** When single local process can't handle concurrent user requests. Start with local; migrate to service architecture only if needed.

## Error Boundaries

### What Fails the Whole Request
- Invalid query syntax
- User not authenticated (if applicable)
- Output path not writable
- Unrecoverable LLM error (e.g., model endpoint permanently down after 7 retries)

**Action:** Print error, exit code 1, preserve state for user inspection

### What Retries (with Backoff)
- Network timeouts (any component)
- API rate limits (429)
- Transient 5xx errors
- LLM temporary quota exhaustion

**Action:** Log retry attempt, checkpoint state, resume automatically or on next run

### What Degrades Gracefully
- LLM unavailable → Show raw abstract instead of summary
- Email delivery fails → Print to stdout, save to file
- Template missing field → Render with default/empty value

**Action:** Log warning, continue with partial result

## Async vs Sync

**Recommendation: Async throughout (all network I/O is async)**

- CLI: Use async handler per command
- Orchestration: Async state machine (await each phase)
- Fetch: Async HTTP client
- LLM: Async API calls with streaming
- Output: Async file I/O

**Why:** Network latency dominates; async prevents blocking CLI while waiting for API responses. No multithreading needed; single event loop + async/await is simpler and safer.

```typescript
// Not this (blocking):
const papers = fetcher.querySync(...)
const digests = papers.map(p => llm.digestSync(p))

// This (async, non-blocking):
const papers = await fetcher.query(...)
const digests = await Promise.all(papers.map(p => llm.digest(p)))
```

## State Management

### What Persists
1. **Fetch cache** (48h TTL)
   - Key: query + parameters
   - Value: [papers] with metadata
   - Storage: SQLite `arxiv_cache` table

2. **In-progress request state** (until complete)
   - Key: request_id
   - Value: { phase, papers, digests, status, error }
   - Storage: SQLite `requests` table
   - Cleanup: Delete after 7 days or on manual `--clean`

3. **User config** (persistent across runs)
   - Key: config keys (api_key, output_dir, email, etc)
   - Value: string/number/boolean
   - Storage: YAML file or .env + env vars
   - Override order: CLI arg > env var > config file > defaults

### What's Ephemeral
- Streaming LLM tokens (buffer in memory, write to file)
- CLI output messages
- Error messages and stack traces

### Checkpoint Strategy
After each major phase, save state:
```
fetch: Save papers + metadata
↓
before_llm: Save ready-to-process papers
↓
after_llm_batch(5): Save completed summaries
↓
before_render: Save all digests
↓
after_render: Mark complete, cleanup state
```

**Recovery:** On crash, inspect `~/.cache/arxiv-digest/requests.db`; user can resume or clear.

## Performance Notes

### Expected Latencies (MVP)
- Parse 10 papers from arXiv: 2-3s (API)
- Summarize 10 papers with LLM: 30-60s (API), displayed streaming
- Render + write markdown: <500ms
- Total: ~40-70s for typical query

### Optimization Opportunities (Phase 5+)
- Batch LLM calls (fewer round-trips)
- Parallel abstract fetching (fetch all abstracts in parallel before LLM)
- Caching summaries (detect duplicate papers, reuse digest)
- CDN for arXiv mirror (if using proxy)

### Token Efficiency (LLM Costs)
- Per-paper prompt: ~500 tokens (query + context + instructions)
- Per-paper output: ~200 tokens (summary)
- 10 papers: ~7000 tokens ≈ $0.01-0.02 (at 2026 Claude pricing)
- Cost scales linearly; budget accordingly

## Sources

- [Rethinking HTTP API Rate Limiting: A Client-Side Approach](https://arxiv.org/html/2510.04516v1)
- [How to handle rate limits - OpenAI Cookbook](https://cookbook.openai.com/examples/how_to_handle_rate_limits)
- [Retries, Fallbacks, and Circuit Breakers in LLM Apps](https://portkey.ai/blog/retries-fallbacks-and-circuit-breakers-in-llm-apps/)
- [Understanding and Handling Errors in LLM/GenAI Applications](https://ai.plainenglish.io/understanding-and-handling-errors-in-llm-genai-applications-a-comprehensive-guide-9892e59c927f)
- [Fallbacks and Retries - liteLLM Documentation](https://deepwiki.com/BerriAI/litellm/7.1-fallbacks-and-retries)
- [Error Handling & Retries: Making LLM Calls Reliable](https://medium.com/@sonitanishk2003/error-handling-retries-making-llm-calls-reliable-ee7722fc2ea9)
- [Building AI Coding Agents for the Terminal](https://arxiv.org/html/2603.05344v1)
- [Command Design Pattern - GeeksforGeeks](https://www.geeksforgeeks.org/system-design/command-pattern/)
- [CLI Tools vs MCP: The Hidden Architecture Behind AI Agents](https://www.the-main-thread.com/p/ai-agents-cli-tools-jbang-java-architects)
- [DataFlow: An LLM-Driven Framework for Unified Data Preparation and Workflow Automation](https://arxiv.org/html/2512.16676v1)
- [Reactive Design Patterns - Chapter 17: State management and persistence](https://livebook.manning.com/book/reactive-design-patterns/chapter-17)
- [State Management Patterns for AI Agents](https://aifluens.com/blog/state-management-patterns)
- [Abstractive Text Summarization: State of the Art, Challenges, and Improvements](https://arxiv.org/html/2409.02413v1)
- [Model Context Protocol (MCP) and Tool Integration](https://arxiv.org/html/2508.02979v1)
