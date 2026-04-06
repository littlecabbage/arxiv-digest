---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
current_phase: 02
status: executing
last_updated: "2026-04-05T13:06:52.809Z"
progress:
  total_phases: 3
  completed_phases: 0
  total_plans: 2
  completed_plans: 0
  percent: 0
---

# Project State: arXiv Paper Digest CLI

**Last Updated:** 2026-04-05  
**Current Phase:** 02
**Overall Progress:** 0% (Roadmap approved, awaiting plan decomposition)

Last activity: 2026-04-05 - Completed quick task 260405-wmr: 添加一个摘要语言设置，默认为中文

---

## Project Reference

**Core Value:** Researchers get 5-minute daily arXiv digests without manual browsing; structured summaries + optional email delivery.

**Current Focus:** Phase 02 — llm-summarization

**Success Threshold:** All three phases integrated end-to-end; MVP launches with <1 hour user setup.

---

## Current Position

Phase: 02 (llm-summarization) — EXECUTING
Plan: 1 of 1
| Item | Status | Details |
|------|--------|---------|
| Phase | Planning | Roadmap complete; Phase 1 plan pending |
| Plans Status | 0/3 phases planned | Phase 1: TBD; Phase 2: TBD; Phase 3: TBD |
| Execution Status | Not started | Awaiting Phase 1 plan decomposition |
| Progress | 0% | ████░░░░░░░░░░░░░░░░░░░░░░░░ |

---

## Phase Tracking

```
Phase 1: Data Pipeline (1-2 weeks)
  Goal: Fetch papers from arXiv API with CLI foundation and strict rate limiting
  Requirements: 8 mapped
  Status: ✓ COMPLETE

Phase 2: LLM Summarization (2-3 weeks)
  Goal: Integrate Claude to generate readable summaries; produce publication-ready Markdown digest
  Requirements: 10 mapped
  Status: Blocked on Phase 1 completion

Phase 3: Email Distribution (1-2 weeks + 5-10 days DNS prep)
  Goal: Send digests to inbox (not spam) with proper authentication and formatting
  Requirements: 7 mapped
  Status: Blocked on Phase 2 completion
```

---

## Coverage Validation

**Requirement Mapping:**

| Category | Requirements | Phase | Count |
|----------|--------------|-------|-------|
| CLI & Data Pipeline | FETCH-01 through FETCH-08 | 1 | 8 |
| LLM Summarization | SUMM-01 through SUMM-10 | 2 | 10 |
| Email & Distribution | EMAIL-01 through EMAIL-07 | 3 | 7 |
| Advanced Features (v2+) | ADV-01 through ADV-05 | 4+ | 5 |

**Total v1 Mapped:** 25/25 (100%)  
**Orphaned Requirements:** None  
**Coverage Status:** ✓ Complete

---

## Performance Metrics

### Phase-Level SLOs

| Phase | Target Duration | Target Cost | Target Quality |
|-------|-----------------|-------------|-----------------|
| Phase 1 | 1-2 weeks | $0 | Fetch 10 papers error-free; zero 429 errors |
| Phase 2 | 2-3 weeks | $30-100 | <2 min/digest; <$0.05 cost; zero hallucinations |
| Phase 3 | 1-2 weeks + 5-10 days prep | $100-500 | 10/10 emails to inbox; proper auth |

### Accumulated Context

**Technology Decisions Locked:**

- Python 3.11+ (core language)
- uv (package manager - fast, Astral)
- Click 8.x+ (CLI framework - lightweight, POSIX-compliant)
- OpenAI-format API client (Anthropic SDK via OpenAI compatibility layer)
- yagmail 0.15.x+ (SMTP email delivery - simplified)
- structlog 23.x+ (structured logging - production-ready)
- SQLite via sqlite3 (local checkpoints - stdlib)
- asyncio + aiohttp (async HTTP, rate limiting via custom semaphore)
- pytest (testing framework)

**Design Anchors:**

- Rate limiting: p-queue(concurrency=1) + forced 3s delays between arXiv API calls
- Metadata validation: Fuzzy-match authors, lock dates, skip missing abstracts
- Cost control: $0.01 per-paper budget; Haiku model for summaries
- Email authentication: SPF/DKIM/DMARC setup required before Phase 3 execution
- Timezone strategy: UTC ISO8601 storage, explicit "today" definition (UTC 00:00-23:59)

**Key Dependencies:**

- Phase 2 requires Phase 1 complete (need working arXiv fetch)
- Phase 3 requires Phase 2 complete (need summarized content to email)
- DNS/email provider setup should start before Phase 3 planning

---

## Accumulated Decisions

### Locked Decisions (No Re-evaluation)

1. **MVP Scope:** Phases 1-2 define MVP; Phase 3 optional before shipping if time permits
2. **CLI Parameters over Config File:** Lower friction for one-off runs; users can script
3. **Markdown Output:** Human-readable, Git-trackable, works in documentation systems
4. **Local SQLite:** No infrastructure dependency, privacy, simplicity for v1
5. **Stateless Fetch:** CLI reads arXiv, processes, outputs; no persistent background jobs

### Open Questions (Resolve During Phase Planning)

1. **Email Provider Choice:** Nodemailer + self-hosted SMTP vs SendGrid/Postmark/AWS SES?
   - Decision Point: Phase 3 planning
   - Impact: SPF/DKIM/DMARC complexity, deliverability confidence

2. **LLM Model Validation:** Haiku sufficient for abstracts, or need Sonnet?
   - Decision Point: Phase 2 planning (test 5-paper samples)
   - Impact: Cost ($0.001/1K vs $0.003/1K tokens) and quality

3. **Caching Strategy:** Implement fetch cache in Phase 1, or defer to Phase 4?
   - Decision Point: Phase 1 planning
   - Impact: Complexity vs repeated API costs

4. **Withdrawn Paper Re-Check Timing:** Re-validate 1 hour before email send, or only at fetch time?
   - Decision Point: Phase 3 planning
   - Impact: False negatives (sending withdrawn papers) vs API quota overhead

---

## Blockers & Risks

### Critical Blockers (Prevent Execution)

None currently. Roadmap complete, all dependencies mapped, tech stack locked.

---

### Quick Tasks Completed

| # | Description | Date | Commit | Directory |
|---|-------------|------|--------|-----------|
| 260405-wmr | 添加一个摘要语言设置，默认为中文 | 2026-04-05 | c671eab | [260405-wmr-add-summary-language](./quick/260405-wmr-add-summary-language/) |

---

### High-Impact Risks

| Risk | Phase | Mitigation | Status |
|------|-------|-----------|--------|
| LLM hallucination (fake authors) | 2 | Metadata validation layer + structured prompts | Mitigated by design |
| arXiv 429 rate limit crashes | 1 | p-queue(concurrency=1) + 3s forced delay | Mitigated by design |
| Email spam folder (30-50%) | 3 | SPF/DKIM/DMARC setup early (5-10 days) | Action: Start DNS setup now |
| Cost explosion (100 papers = $1+) | 2 | Per-paper $0.01 budget + Haiku model | Mitigated by design |
| Timezone DST bugs | 3 | UTC storage + explicit "today" definition | Mitigated by design |

### Assumptions to Validate

1. **arXiv API rate limits:** Official docs say "1 request/3 seconds"; validate empirically in Phase 1
2. **LLM quality sufficient:** Haiku summaries useful for abstracts; validate with 5-paper sample in Phase 2
3. **Email deliverability feasible:** SPF/DKIM/DMARC setup sufficient; validate with real providers in Phase 3
4. **User has SMTP access:** Can provide Gmail/AWS SES credentials or self-hosted SMTP

---

## Session Continuity

### Previous Sessions

**2026-04-05 - Initial Research & Planning:**

- Research synthesis completed (STACK.md, FEATURES.md, ARCHITECTURE.md, PITFALLS.md)
- Requirements consolidated (25 v1 requirements, 5 v2+ deferred)
- Roadmap structure finalized (3-phase MVP: 1-2 weeks each + 5-10 days DNS prep)
- Risk mapping completed (6 critical mitigations locked by design)

### Next Session Tasks

1. **Phase 1 Plan Decomposition** (`/gsd-plan-phase 1`)
   - Break "Data Pipeline" into executable plans (CLI scaffold, API integration, rate limiting, error handling)
   - Define per-plan success criteria and acceptance tests
   - Estimate time per plan component
   - Assign dependencies and critical path

2. **Email Provider Selection** (Pre-Phase 3 planning)
   - Evaluate Nodemailer + self-hosted vs SendGrid/Postmark/AWS SES
   - Select provider and initiate DNS/SPF/DKIM/DMARC setup (5-10 day lead time)

3. **LLM Model Validation** (Phase 2 planning)
   - Prototype Haiku vs Sonnet summaries on 5-paper sample
   - Measure cost, latency, hallucination rate
   - Lock model choice for Phase 2 implementation

4. **SQLite Schema Finalization** (Phase 1 planning)
   - Confirm checkpoint logic, TTL policies, recovery mechanisms
   - Create migration scripts for local dev + production

---

## Notes & Observations

### What's Working Well

- **Requirement coverage:** 100% of v1 scope mapped to phases; no orphans
- **Risk transparency:** All critical mitigation strategies locked before execution
- **Tech stack consensus:** No ambiguity on core dependencies; all mature + maintained
- **Natural phase boundaries:** Phase 1 → 2 → 3 form clear delivery milestones, not arbitrary splits

### Potential Friction Points

1. **Timezone DST testing:** Requires coordinated testing on Mar 8, Jun 15, Nov 1 (DST transition dates)
   - Mitigation: Document test plan in Phase 3; flag calendar for real execution

2. **Email deliverability:** Highly dependent on DNS setup timing and email provider behavior
   - Mitigation: Start DNS setup during Phase 1; don't wait for Phase 3 planning

3. **LLM hallucination validation:** Requires manual audit of 5 digests to confirm accuracy
   - Mitigation: Build validation checklist in Phase 2 plan; assign QA owner

4. **arXiv pagination edge cases:** 2000+ result sets need empirical testing
   - Mitigation: Plan Phase 1 testing with high-volume categories (cs.AI, physics.astro-ph)

---

## Links & References

**Project Files:**

- `.planning/PROJECT.md` - Core value & constraints
- `.planning/REQUIREMENTS.md` - Full v1 + v2 requirements with traceability
- `.planning/ROADMAP.md` - Detailed phase breakdown
- `.planning/research/SUMMARY.md` - Research synthesis (architecture, pitfalls, tech stack)

**External Resources:**

- arXiv API Docs: https://arxiv.org/api/help/intro
- Claude API Docs: https://docs.anthropic.com
- Nodemailer Docs: https://nodemailer.com/
- p-queue: https://github.com/sindresorhus/p-queue

---

**Status:** Executing Phase 02
