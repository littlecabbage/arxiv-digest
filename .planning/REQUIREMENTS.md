# Requirements: arXiv Paper Digest CLI

**Date:** 2026-04-05  
**Based on:** Research synthesis (STACK.md, FEATURES.md, ARCHITECTURE.md, PITFALLS.md)  
**Status:** Ready for roadmap planning

---

## Product Overview

**arXiv Daily Digest** is a lightweight Node.js CLI tool that:
1. **Fetches** academic papers from arXiv API (specified category, date range)
2. **Summarizes** papers with Claude LLM (1-2 sentence summaries)
3. **Delivers** daily reports as Markdown files or emails

**Target User:** Individual researchers or small teams who need daily updates on arXiv papers without manual browsing.

**MVP Scope:** Phases 1-2 (~4-5 weeks). User runs `arxiv-digest digest --query "machine learning" --max 5 --output digest.md` and gets a readable Markdown report within 2 minutes, costing <$0.05.

---

## Functional Requirements

### Phase 1: Data Pipeline (1-2 weeks)

**Command:** `arxiv-digest search --query "topic" --days 7 --max 10`

**Must have:**
- [ ] CLI argument parsing (query, days, max results)
- [ ] arXiv API integration (fetch papers by query, date range)
- [ ] Retrieve metadata: title, authors, abstract, submission date, arXiv URL, is_withdrawn
- [ ] Rate limiting: 1 concurrent request + 3-second forced delay between API calls
- [ ] Handle pagination (results >2000)
- [ ] Error handling: API down, no results, invalid flags, rate limits
- [ ] Output: terminal table listing; save raw metadata to JSON
- [ ] Validation: confirm results count matches API response

**Constraints:**
- Zero concurrent API requests (p-queue with concurrency=1)
- Respect arXiv's 1 request per 3 seconds policy
- Skip withdrawn papers (check `is_withdrawn` flag)
- Store all dates in UTC ISO8601 format

**Success Criteria:**
- Fetch 10 papers without errors
- Handle 100+ paper result sets with pagination
- Zero 429 rate limit errors
- Elapsed time <30 seconds for 10 papers

---

### Phase 2: LLM Summarization (2-3 weeks)

**Command:** `arxiv-digest digest --query "topic" --max 5 --output digest.md`

**Must have:**
- [ ] Claude integration via @anthropic-ai/sdk (Haiku model for cost efficiency)
- [ ] Generate 1-2 sentence plain-language summaries per paper
- [ ] Metadata validation layer:
  - Fuzzy-match authors (LLM output vs arXiv list, >90% confidence)
  - Lock submission date (never infer from LLM)
  - Skip papers with missing/truncated abstracts
- [ ] Markdown report generation:
  ```markdown
  # arXiv Digest: {{ query }}
  
  Generated: {{ date }}  
  Papers: {{ count }}
  
  ## Summaries
  
  - [Title](url) by Author1, Author2
    - LLM summary (1-2 sentences)
  ```
- [ ] Cost tracking: display tokens used, estimated cost
- [ ] Error handling: timeout, rate limit, quota exceeded, context limit, fallback to raw abstract
- [ ] Quality checks: flag summaries <50 chars, truncated abstracts, withdrawn papers

**Constraints:**
- Per-paper budget: max $0.01 (prevents cost explosion)
- Use Haiku for summaries (cheapest, sufficient for abstract summarization)
- Validate all LLM outputs against arXiv metadata before including
- UTF-8 encoding validation + MIME headers for email compatibility
- No inferences on missing data (dates, authors, citations)

**Success Criteria:**
- Generate 5-paper digest in <2 minutes
- Total cost <$0.05 per digest
- Zero hallucinated metadata (audit 5 samples manually)
- Graceful degradation for missing abstracts (show title+authors+link, no summary)

---

### Phase 3: Email Distribution (1-2 weeks + 5-10 days DNS prep)

**Command:** `arxiv-digest digest --query "topic" --max 5 --email user@example.com`

**Must have:**
- [ ] Nodemailer SMTP integration (support Gmail, AWS SES, custom SMTP)
- [ ] Plain text + HTML email templates
- [ ] Retry logic: exponential backoff (1s, 2s, 4s, 8s, 16s; max 5 attempts)
- [ ] Email authentication setup:
  - SPF record (DNS)
  - DKIM signing (DNS + key rotation)
  - DMARC policy (DNS)
- [ ] CAN-SPAM compliance: include unsubscribe link
- [ ] Unsubscribe mechanism (basic: store suppression list in local file)
- [ ] Subject line: `[ArXiv Digest] {{ query }} - {{ date }}`
- [ ] Include: paper titles, summaries, direct arXiv links

**Constraints:**
- SPF/DKIM/DMARC configured before ANY user testing (5-10 day DNS propagation)
- UTC-based delivery time definition (no timezone ambiguity)
- Revalidate withdrawn papers 1 hour before sending
- Test with real email providers (Gmail, Outlook, Yahoo, corporate)
- Monitor bounce rate <0.3%, complaint rate <0.1%

**Success Criteria:**
- 10 test emails successfully land in inbox (not spam folder)
- Proper authentication headers (SPF pass, DKIM pass, DMARC none/pass)
- Email formatting correct (readable on desktop + mobile)

---

### Phase 4+: Advanced Features (conditional, after MVP ships)

Defer until user feedback validates demand:
- [ ] Scheduled digests (cron / AWS Lambda integration)
- [ ] Caching and deduplication (48h arXiv, 7d LLM digests)
- [ ] Multi-provider LLM support (OpenAI fallback via Vercel AI SDK)
- [ ] Category-specific prompts (CS vs Biology vs Math)
- [ ] Author/institution filtering
- [ ] Web UI dashboard
- [ ] Per-user quotas (free: 10 papers/day; paid: unlimited)

---

## Non-Functional Requirements

### Performance
- Phase 1: Fetch 10 papers in <30 seconds (API-limited, not client-limited)
- Phase 2: Summarize 5 papers in <2 minutes (LLM inference cost dominates)
- Phase 3: Send email in <5 seconds (SMTP network-limited)

### Reliability
- Graceful degradation: LLM down → show raw abstract; email down → print to stdout
- Resumable: checkpoint state after each phase (via SQLite); user can retry on failure
- Error classification: retry-able (429, 5xx, timeout) vs fail-fast (invalid query, permission denied)

### Cost Control
- Per-digest budget: <$0.05 (Phase 2 + 3)
- Use cheapest sufficient model (Haiku for summaries, Sonnet for quality tasks only if needed later)
- Token counting before API calls; reject if over budget

### Security
- No hardcoded API keys (use .env for development, environment variables for production)
- Sanitize LLM inputs to prevent prompt injection (quote paper metadata)
- UTF-8 validation to prevent encoding attacks
- No user authentication in v1 (single-user CLI; manual .env sharing for team use)

### Compatibility
- Node.js 20+ LTS (non-negotiable for Commander.js and native fetch)
- Cross-platform: macOS, Linux, Windows (test on each during Phase 3)
- UTF-8 throughout (arXiv has international author names)

---

## Technical Stack

**Language & Build:**
- TypeScript 5.x
- esbuild (compilation), tsx (development)
- Node.js 20+ LTS

**Core Dependencies:**
- **CLI:** Commander.js 14.0.3+ (zero dependencies, 18ms startup)
- **HTTP:** node:fetch (native, no package needed)
- **LLM:** @anthropic-ai/sdk 0.82.0+ (official Anthropic SDK)
- **Email:** Nodemailer 6.9.x+ (SMTP flexibility)
- **Logging:** Pino 10.3.1+ (fast, structured JSON)
- **Config:** dotenv 17.4.0+ (dev), process.env (prod)
- **State:** SQLite via better-sqlite3 (local checkpoints)
- **Concurrency:** p-queue (rate limiting)

**Do NOT use:**
- ~~LangChain~~ (overkill for CLI; use Anthropic SDK directly)
- ~~Vercel AI SDK~~ (defer multi-provider support to Phase 4)
- ~~arxiv-api npm package~~ (arXiv API is simple; use native fetch)
- ~~Web framework~~ (CLI only; Web UI is Phase 4+)
- ~~Remote database~~ (local SQLite for v1; scale later if needed)

---

## Data Model

### SQLite Schema

```sql
-- Fetch cache
CREATE TABLE fetch_cache (
  id INTEGER PRIMARY KEY,
  query TEXT NOT NULL,
  result_json TEXT,
  fetched_at DATETIME,
  ttl_hours INTEGER DEFAULT 48
);

-- In-progress digests (support resumption)
CREATE TABLE digests (
  id INTEGER PRIMARY KEY,
  query TEXT,
  max_papers INTEGER,
  phase TEXT, -- 'fetch', 'summarize', 'send'
  papers_json TEXT,
  summaries_json TEXT,
  status TEXT, -- 'pending', 'in_progress', 'completed', 'failed'
  error TEXT,
  created_at DATETIME,
  updated_at DATETIME
);

-- Email delivery log
CREATE TABLE email_log (
  id INTEGER PRIMARY KEY,
  recipient TEXT,
  subject TEXT,
  sent_at DATETIME,
  status TEXT, -- 'sent', 'bounced', 'complained', 'suppressed'
  suppressed_until DATETIME -- unsubscribe TTL
);
```

### Paper Metadata (from arXiv)

```typescript
interface Paper {
  id: string;                  // arXiv ID (e.g., "2404.12345")
  title: string;
  authors: string[];           // ["Author1", "Author2"]
  abstract: string;            // Full abstract or empty
  submission_date: string;     // ISO8601 UTC (e.g., "2026-04-05T15:30:00Z")
  arxiv_url: string;           // https://arxiv.org/abs/2404.12345
  is_withdrawn: boolean;       // Skip if true
  version: number;             // Latest version
}

interface Summary {
  paper_id: string;
  summary_text: string;        // 1-2 sentences
  tokens_used: number;
  cost: number;
  model: string;               // "claude-haiku-4-5-20251001"
  confidence_score: number;    // 0-1; <0.8 flag for manual review
  generated_at: string;        // ISO8601 UTC
}
```

---

## Constraints & Assumptions

### Hard Constraints (cannot violate)
1. **arXiv rate limit:** 1 request per 3 seconds, globally per machine. Enforce via p-queue(concurrency=1) + forced 3s delays.
2. **LLM context:** Claude models have context limits. Summarization must handle abstracts up to ~2000 tokens.
3. **Email compliance:** CAN-SPAM requires unsubscribe link. SPF/DKIM/DMARC needed for inbox delivery.
4. **No auth in v1:** Single-user CLI. Team use requires manual .env file sharing (no database).

### Assumptions (validate in planning/execution)
1. **arXiv API stable:** Assume no breaking changes; test with production API during Phase 1.
2. **LLM quality sufficient:** Assume Claude Haiku can generate useful 1-2 sentence summaries for academic abstracts; validate with 5 sample papers in Phase 2.
3. **Email deliverability feasible:** Assume SPF/DKIM/DMARC setup is sufficient to avoid spam folder; test with real providers in Phase 3.
4. **User has SMTP access:** Assume user can provide Gmail/AWS SES credentials or use Nodemailer-compatible SMTP server.
5. **Timezone issues are solvable:** Assume UTC-based storage + explicit time definitions prevent DST bugs.

---

## Out of Scope (v1)

- **Web UI** (separate product)
- **PDF parsing** (unnecessary; abstracts + links sufficient)
- **User authentication** (v1 is single-user CLI)
- **Custom ML models** (use off-the-shelf LLM)
- **Real-time updates** (daily digest only)
- **Plagiarism detection** (not part of summarization)
- **Cross-source aggregation** (arXiv only)
- **Translation** (English only for MVP)
- **Author credentialing** (arXiv doesn't provide; link to profile)

---

## Success Criteria (Acceptance)

### Phase 1 Complete
- [ ] CLI accepts query, days, max args without crashing
- [ ] 10 papers fetched from arXiv without 429 errors
- [ ] Pagination handles 100+ result sets
- [ ] Dates stored in UTC ISO8601
- [ ] Withdrawn papers correctly flagged and skipped
- [ ] JSON output is valid and schema-compliant

### Phase 2 Complete
- [ ] 5-paper digest generated in <2 minutes
- [ ] Total cost <$0.05 (token count verified)
- [ ] 5 manually audited summaries contain zero hallucinated metadata
- [ ] Markdown output is readable and properly formatted
- [ ] Missing abstracts result in graceful fallback (no error)
- [ ] UTF-8 special characters preserved in output

### Phase 3 Complete
- [ ] 10 test emails land in inbox (Gmail, Outlook, Yahoo tested)
- [ ] SPF/DKIM/DMARC all pass verification
- [ ] Email body renders correctly on desktop + mobile
- [ ] Unsubscribe link functional
- [ ] Retry logic tested (simulate 1 failed delivery, then success)

---

## Known Risks & Mitigations

| Risk | Impact | Mitigation | Phase |
|------|--------|-----------|-------|
| **LLM hallucination** | Credibility loss (false authors/dates) | Metadata validation layer (fuzzy match, date lock) | 2 |
| **arXiv 429 rate limit** | Digest generation fails | p-queue(1) + 3s forced delay | 1 |
| **Email spam folder** | Users never see digest | SPF/DKIM/DMARC setup + email provider | 3 |
| **Cost explosion** | $0.05 → $5+ per digest | Per-paper budget + Haiku model | 2 |
| **Timezone DST bug** | Duplicate/missed papers during DST transition | UTC storage, explicit "today" definition, DST test days | 3 |
| **Withdrawn paper in digest** | User discovers "[WITHDRAWN]" after send | Check API again 1h before send | 3 |
| **Pagination data loss** | Digest misses 1000+ papers | Validate result count vs fetched; retry if mismatch | 1 |

---

## Glossary

- **arXiv API:** REST API for searching academic papers. Rate limited to 1 request/3 seconds. Returns Atom XML.
- **Claude Haiku:** Smallest Claude model; fastest + cheapest. Suitable for summarization.
- **p-queue:** JavaScript library for managing concurrent operations. Used to enforce concurrency=1 for arXiv requests.
- **SPF/DKIM/DMARC:** Email authentication protocols. Prevent spam folder placement.
- **Markdown:** Plain-text format for reports. Easy to version control and share.
- **UTC ISO8601:** Standard datetime format (e.g., "2026-04-05T15:30:00Z"). Prevents timezone confusion.
- **Withdrawn:** arXiv papers that authors remove due to errors, plagiarism, etc. Flag in API response.

---

## Next Steps

**For roadmap planning:**
1. Break Phase 1-3 into granular tasks (CLI scaffold, API integration, LLM prompt, etc.)
2. Assign dependencies and critical path
3. Define per-phase verification + UAT criteria
4. Estimate timelines and resource allocation

**Immediate actions (before Phase 1 planning):**
1. Confirm Anthropic API quota access
2. Choose email provider (Nodemailer + self-hosted SMTP vs SendGrid/Postmark)
3. Acquire arXiv API test account (usually immediate)
4. Finalize CLI command structure (flags, help text, error messages)
