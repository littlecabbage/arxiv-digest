# arXiv Paper Digest CLI – Roadmap

## Project Overview

arXiv Paper Digest CLI automates the researcher's daily workflow: fetch academic papers from arXiv in a specified domain, generate concise AI-powered summaries, and deliver them as structured Markdown reports or emails. This solves the critical pain point of manual arXiv browsing—researchers waste hours scanning abstracts when an LLM can extract key innovations in seconds. The tool targets individual researchers and small teams who need daily updates on their field without cognitive overhead.

---

## Phase Structure

- [ ] **Phase 1: Data Pipeline** – Fetch papers from arXiv API with CLI foundation and strict rate limiting
- [ ] **Phase 2: LLM Summarization** – Integrate Claude to generate readable summaries; produce publication-ready Markdown digests
- [ ] **Phase 3: Email Distribution** – Send digests to inbox (not spam) with proper authentication and formatting

---

## Phase Details

### Phase 1: Data Pipeline

**Goal:** Fetch papers from arXiv API with CLI foundation and strict rate limiting; enable reproducible daily searches without API errors or data loss.

**Depends on:** Node.js 20+ LTS, Commander.js, p-queue

**Requirements:** 
- FUNC-001: CLI argument parsing (query, days, max results)
- FUNC-002: arXiv API integration (fetch papers by query, date range)
- FUNC-003: Retrieve metadata (title, authors, abstract, submission date, arXiv URL, is_withdrawn)
- FUNC-004: Rate limiting (1 concurrent request + 3-second forced delay between API calls)
- FUNC-005: Handle pagination (results > 2000)
- FUNC-006: Error handling (API down, no results, invalid flags, rate limits)
- FUNC-007: Output terminal table and save raw metadata to JSON
- FUNC-008: Validation (confirm results count matches API response)
- NFUNC-001: Fetch 10 papers in < 30 seconds
- NFUNC-002: Zero concurrent API requests (p-queue concurrency=1)
- NFUNC-003: UTC ISO8601 date storage

**Scope:**

- `arxiv-digest search --query "topic" --days 7 --max 10` command
- arXiv Atom feed parsing (native fetch)
- Rate limiting enforcement (p-queue with concurrency=1, 3-second forced delays)
- Pagination logic for 100+ result sets
- Withdrawn paper detection via `is_withdrawn` API flag
- JSON output schema with full metadata
- Terminal table listing with paper counts and elapsed time
- Error classification (retry-able vs fail-fast)
- Validation: verify fetched_count ≥ result_count match

**Out of Scope:**

- LLM summarization (Phase 2)
- Email delivery (Phase 3)
- Caching beyond session (Phase 4)
- Configuration file management (CLI parameters only)
- Multi-category batching (one category per command; user can loop)

**Success Criteria** (what must be TRUE when Phase 1 completes):

1. User can run `arxiv-digest search --query "machine learning" --days 7 --max 10` and fetch papers error-free in < 30 seconds
2. CLI handles pagination correctly; fetching 100+ papers from a high-volume category produces no data loss (verified via result_count check)
3. Zero 429 rate limit errors over 50 consecutive API calls; backoff is smooth and transparent
4. All dates stored in ISO8601 UTC format (no timezone confusion); verified by inspection of JSON output
5. Withdrawn papers are correctly identified via API flag and either skipped or marked "[WITHDRAWN]" in output
6. JSON schema is valid and matches documented Paper interface (id, title, authors, abstract, submission_date, arxiv_url, is_withdrawn, version)
7. Terminal output shows paper count, elapsed time, and any warnings (e.g., "3 withdrawn papers skipped")

**Risks & Mitigations:**

| Risk | Mitigation | Owner |
|------|-----------|-------|
| 429 rate limit crashes CLI | p-queue(concurrency=1) + mandatory 3-second delay between requests; exponential backoff for 429 with max 60s jitter | Phase 1 implementation |
| Pagination data loss (> 2000 results) | Verify result_count from API ≥ fetched_count; log any mismatch; skip send if count doesn't align | Phase 1 testing |
| Timezone bugs (DST transition, UTC ambiguity) | Store all dates as ISO8601 UTC strings; never infer local time; document "today" as UTC 00:00–23:59 | Phase 1 implementation |
| arXiv API breaking changes | Test against production API during implementation; monitor breaking-changes channel | Phase 1 execution |
| Missing abstract edge case | Gracefully handle empty abstract field; mark in output; do not fail LLM later | Phase 1 testing |

**Estimate:** 1–2 weeks (CLI scaffolding with Commander, arXiv API integration, rate limiting discipline, pagination loop, error handling, terminal formatting)

---

### Phase 2: LLM Summarization

**Goal:** Integrate Claude to generate readable summaries; produce publication-ready Markdown digest with metadata validation and cost tracking.

**Depends on:** Phase 1 complete (arXiv fetch working), Anthropic API key + quota

**Requirements:**
- FUNC-009: Claude integration via @anthropic-ai/sdk (Haiku model for cost efficiency)
- FUNC-010: Generate 1–2 sentence plain-language summaries per paper
- FUNC-011: Metadata validation layer (fuzzy-match authors, lock submission date, graceful degrade on missing abstract)
- FUNC-012: Markdown report generation with frontmatter, category sections, paper cards
- FUNC-013: Cost tracking (display tokens used, estimated cost per paper and total)
- FUNC-014: Error handling (timeout, rate limit, quota exceeded, context limit, fallback to raw abstract)
- FUNC-015: Quality checks (flag summaries < 50 chars, truncated abstracts, withdrawn papers)
- NFUNC-004: Generate 5-paper digest in < 2 minutes
- NFUNC-005: Per-digest cost < $0.05 (< $0.01 per paper)
- NFUNC-006: UTF-8 encoding validation + MIME headers for email compatibility
- NFUNC-007: Validate all LLM outputs against arXiv metadata before including

**Scope:**

- `arxiv-digest digest --query "topic" --max 5 --output digest.md` command
- Claude Haiku integration (Anthropic SDK, structured prompts)
- Per-paper 1–2 sentence summary generation
- Metadata validation: fuzzy-match LLM-generated author names against arXiv list (> 90% confidence); lock submission_date from API (never infer from LLM)
- Graceful degradation for missing/truncated abstracts (show title + authors + link, skip LLM)
- Markdown report structure: frontmatter (title, date, paper count), paper cards (title+link, authors, summary)
- Token counting before API calls; per-paper budget enforcement (reject if > $0.01)
- Retry logic: exponential backoff (1s, 2s, 4s, 8s, 16s; max 5 attempts); circuit breaker (> 50% failures/60s → reject 5 min)
- UTF-8 validation on all inputs; MIME charset=UTF-8 for email downstream
- Encoding normalization (Unicode NFC form)
- Cost report: tokens per paper, total cost, confidence flags for manual review

**Out of Scope:**

- Email delivery (Phase 3)
- Caching digests (Phase 4)
- Multi-provider LLM support (Phase 4)
- Category-specific prompt optimization (Phase 4)
- Web UI or dashboard (Phase 4+)

**Success Criteria** (what must be TRUE when Phase 2 completes):

1. User runs `arxiv-digest digest --query "machine learning" --max 5 --output digest.md` and receives a readable Markdown file in < 2 minutes
2. Total cost for 5-paper digest is < $0.05; cost tracking is accurate (verified via token count inspection)
3. Five manually audited digests show zero hallucinated metadata (no false author names, no invented dates, no fabricated citations)
4. Markdown output is properly formatted: frontmatter present, paper cards readable, special characters (accents, math, CJK) preserved correctly
5. Papers with missing abstracts gracefully degrade: title, authors, and link are shown; no LLM summary attempted; no error thrown
6. UTF-8 special characters in all languages are preserved end-to-end (test with French accents, Greek letters, Chinese characters)
7. Cost tracking displays confidence scores; any summary < 50 characters or with truncated abstract is flagged for manual review

**Risks & Mitigations:**

| Risk | Mitigation | Owner |
|------|-----------|-------|
| LLM hallucination (false authors, invented dates) | Metadata validation layer: fuzzy-match authors vs arXiv list (> 90% threshold); lock submission_date from API (never infer); structured prompt: "Use only provided metadata; do not infer missing data" | Phase 2 implementation + testing |
| Cost explosion (100 papers = $1+ instead of $0.05) | Per-paper budget ($0.01 max); Haiku model (cheapest sufficient); token count before API call; reject if over budget | Phase 2 implementation |
| Missing/truncated abstracts cause LLM to hallucinate | Check abstract length before LLM (reject if < 100 chars or truncated flag set); graceful fallback: title + authors + link, no summary | Phase 2 implementation |
| Withdrawn papers in digest | Re-check arXiv API 1 hour before sending (or before LLM if Phase 2 standalone); skip if withdrawn | Phase 2 implementation |
| Encoding corruption (email charsets) | UTF-8 validate all inputs; set MIME Content-Type: text/plain; charset=UTF-8; normalize Unicode to NFC form | Phase 2 implementation + Phase 3 testing |

**Estimate:** 2–3 weeks (Anthropic SDK integration, structured prompt engineering, metadata validation layer, token counting, retry logic, test suite with 5+ mock LLM scenarios, manual audit of 5 samples)

---

### Phase 3: Email Distribution

**Goal:** Send digests to inbox (not spam) with proper authentication and formatting; enable teams to receive daily updates without manual intervention.

**Depends on:** Phase 2 complete (summarized content ready), email provider account (Gmail, AWS SES, SendGrid, or self-hosted SMTP), DNS access for SPF/DKIM/DMARC setup (5–10 days prior to Phase 3 execution)

**Requirements:**
- FUNC-016: Nodemailer SMTP integration (support Gmail, AWS SES, custom SMTP)
- FUNC-017: Plain text + HTML email templates
- FUNC-018: Retry logic (exponential backoff 1s, 2s, 4s, 8s, 16s; max 5 attempts)
- FUNC-019: Email authentication setup (SPF record, DKIM signing, DMARC policy)
- FUNC-020: CAN-SPAM compliance (include unsubscribe link + suppression list)
- FUNC-021: Subject line with query and date
- FUNC-022: Revalidate withdrawn papers 1 hour before sending
- NFUNC-008: Send email in < 5 seconds (SMTP network-limited)
- NFUNC-009: Bounce rate < 0.3%, complaint rate < 0.1%
- NFUNC-010: SPF/DKIM/DMARC pass verification across Gmail, Outlook, Yahoo

**Scope:**

- `arxiv-digest digest --query "topic" --max 5 --email user@example.com` command
- Nodemailer SMTP integration (support Gmail, AWS SES, custom SMTP servers)
- Plain text email template (readable on all clients; preserved formatting)
- HTML email template (rich formatting for desktop + mobile; responsive design)
- Retry logic: exponential backoff (1s, 2s, 4s, 8s, 16s; max 5 attempts); circuit breaker for failed deliveries
- SPF/DKIM/DMARC authentication records (documented setup guide; must be configured before testing)
- Withdrawn paper re-validation: check arXiv API 1 hour before email send; skip if withdrawn
- CAN-SPAM compliance: unsubscribe link in email header and footer; suppression list stored locally
- Subject line: `[ArXiv Digest] {{ query }} - {{ date }}`
- Email body: paper titles, summaries, direct arXiv links, metadata (authors, date)
- Timezone handling: UTC-centric; explicit definition of "today" as UTC 00:00–23:59
- Unsubscribe mechanism: basic file-based suppression list; email lookup before send

**Out of Scope:**

- Scheduled delivery / cron jobs (Phase 4)
- SMS or Slack delivery (future)
- Analytics, bounce handling, or feedback loops (Phase 4+)
- Web UI for unsubscribe (Phase 4+)
- Multi-user authentication / team collaboration (Phase 4+)

**Success Criteria** (what must be TRUE when Phase 3 completes):

1. Send 10 test emails across Gmail, Outlook, Yahoo, and corporate mail servers; all arrive in inbox (not spam folder)
2. SPF, DKIM, and DMARC authentication records all pass verification (tested via mail header analyzer; no warnings)
3. Email formatting is correct on desktop and mobile clients; UTF-8 encoding preserves all special characters
4. Withdrawn papers are revalidated 1 hour before send; if flagged withdrawn, they are excluded from email (no manual override)
5. Timezone handling is explicit and documented: all digests are anchored to UTC (e.g., "digest of papers submitted 2026-04-05 UTC 00:00–23:59")
6. Unsubscribe link is functional; suppressed users are never emailed in future runs
7. Email subject line is clear and unique (e.g., "[ArXiv Digest] machine learning - 2026-04-05")

**Risks & Mitigations:**

| Risk | Mitigation | Owner |
|------|-----------|-------|
| 30–50% spam folder rate | Configure SPF/DKIM/DMARC records **before** Phase 3 execution (5–10 day DNS propagation); use professional email provider (SendGrid, Postmark, AWS SES) with built-in reputation; avoid spam trigger words ("free", "urgent", "guarantee"); include unsubscribe link (CAN-SPAM); monitor bounce < 0.3%, complaint < 0.1% | Phase 3 setup + testing |
| Timezone ambiguity (DST, user vs UTC) | UTC-centric design: store all dates as ISO8601 UTC; explicit definition: "today = UTC 00:00–23:59"; test during DST transition (March 8, June 15, Nov 1); never infer user timezone from IP | Phase 3 implementation |
| Withdrawn papers in sent emails | Re-check arXiv API 1 hour before email send; skip any withdrawn papers; log for audit | Phase 3 implementation |
| Encoding corruption in email headers/body | UTF-8 validate all inputs; set MIME charset=UTF-8; normalize Unicode to NFC; test with accented names, Greek symbols, CJK characters | Phase 3 implementation + testing |

**Estimate:** 1–2 weeks for implementation + 5–10 days pre-setup (DNS/email provider configuration; must start in parallel with Phase 2)

---

## Integration Points

```
Phase 1 Output (papers.json via arXiv API)
        ↓
Phase 2 Input (fetch) → Claude summarization → Output (digest.md)
        ↓
Phase 3 Input (digest.md) → Email rendering → Output (sent confirmation + delivery log)
```

**Data Contracts:**

- **Phase 1 → Phase 2:** JSON array of Paper objects (id, title, authors, abstract, submission_date UTC, arxiv_url, is_withdrawn, version)
- **Phase 2 → Phase 3:** Markdown file with frontmatter + paper summaries; cost report; metadata validation results
- **Phase 3:** Email delivery log stored in SQLite; suppression list maintained

**Critical Dependencies:**

- Phase 2 **requires** Phase 1 (cannot summarize papers that don't exist)
- Phase 3 **requires** Phase 2 (email sends summarized content, not raw data)
- Phase 3 **pre-setup** (DNS/SMTP) must start **before** Phase 3 implementation begins (5–10 day lead time)

---

## Post-MVP (Phase 4+)

Delayed until user feedback validates demand:

- **Caching** (48h arXiv metadata cache, 7d digest deduplication)
- **Scheduled delivery** (cron/AWS Lambda integration for daily digests)
- **Multi-provider LLM support** (OpenAI fallback via Vercel AI SDK)
- **Category-specific prompt optimization** (CS vs Biology vs Math tone)
- **Author/institution filtering** (exclude known bad actors; boost known experts)
- **Web UI dashboard** (configuration, history, analytics)
- **Team collaboration** (shared digest lists, per-user quotas)
- **Translation support** (non-English abstracts)

---

## Success Criteria (Project Level)

- ✓ Phase 1: `arxiv-digest search --query "machine learning" --days 7 --max 10` fetches papers reliably, zero 429 errors, handles pagination
- ✓ Phase 2: `arxiv-digest digest --query "machine learning" --max 5 --output digest.md` produces publication-ready Markdown in < 2 minutes, < $0.05 cost, zero hallucinated metadata
- ✓ Phase 3: `arxiv-digest digest --query "machine learning" --max 5 --email user@example.com` delivers to inbox (not spam), proper authentication, readable formatting
- ✓ All three phases integrated end-to-end without manual intervention
- ✓ Complete workflow demonstrable in one session: search → summarize → email, < 3 minutes total
- ✓ < 1 hour setup for first user (install, configure API keys + SMTP, run command)

---

## Timeline

```
Week 1–2:     Phase 1 – CLI scaffolding + arXiv API + Rate Limiting
              (parallel: Start DNS/email provider setup for Phase 3)

Week 3–5:     Phase 2 – LLM integration + Validation + Cost Tracking

Week 6–7:     Phase 3 – SMTP + Email Authentication (+ 5–10 days pre-setup for DNS)
              ↓
          MVP Launch (all phases integrated)
              ↓
Week 8+:      Phase 4+ – Optional features (if demand validated)
```

---

## Known Unknowns / Research Before Phase Execution

| Question | Resolution | Timing | Impact |
|----------|-----------|--------|--------|
| Exact arXiv rate limit threshold | Empirical testing (100+ requests, measure actual 429 response time) | Phase 1 execution | Refine p-queue delay if needed |
| LLM hallucination rates (baseline) | A/B test prompts on 10-paper sample; measure false author rate | Phase 2 execution | May need stronger validation layer |
| Email deliverability gaps by provider | Test across Gmail, Outlook, Yahoo, corporate servers; measure spam folder rate | Phase 3 execution | May require email provider switch or DNS tuning |
| Optimal summary length preference | User feedback post-Phase 2 MVP | Post-launch | May adjust prompt for Phase 4 |
| Team vs single-user demand | User interviews post-launch | Post-launch | Informs Phase 4 scope (team features) |

---

## Progress Tracking

| Phase | Status | Notes |
|-------|--------|-------|
| Phase 1: Data Pipeline | Not started | CLI scaffolding, arXiv integration, rate limiting |
| Phase 2: LLM Summarization | Not started | Anthropic SDK, metadata validation, cost tracking |
| Phase 3: Email Distribution | Pre-setup | DNS/email provider configuration (5–10 days) |
| **MVP Launch** | — | All three phases integrated |
| Phase 4+: Advanced Features | Pending user feedback | Caching, scheduling, multi-provider, UI |

---

**Last updated:** 2026-04-05 (Initial roadmap creation)  
**Granularity:** Coarse (3 delivery phases + Phase 4+)  
**Coverage:** 100% requirement mapping (all FUNC-* and NFUNC-* requirements assigned to phases)
