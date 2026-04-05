# arXiv Daily Digest

## What This Is

一个命令行工具，自动拉取arXiv指定分类的最新论文，用LLM生成简洁摘要，保存为分类式Markdown日报并可选发送邮件。让研究团队快速掌握领域最新动态而无需手动浏览arXiv。

## Core Value

用户能在5分钟内获得当天关键论文的结构化摘要，无需逐篇阅读，并可灵活选择邮件或本地文件接收。

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] User can run CLI command with arXiv category (e.g. `arxiv-digest cs.AI`) to fetch today's papers
- [ ] System retrieves paper metadata from arXiv API (title, authors, abstract, link)
- [ ] LLM generates 1-2 sentence summary for each paper highlighting key innovation
- [ ] Output is structured Markdown file organized by arXiv category/subcategory
- [ ] Markdown file is saved locally to `reports/YYYY-MM-DD.md` directory
- [ ] User can send generated summary via email using SMTP configuration
- [ ] Command-line parameters control LLM provider (OpenAI/Anthropic/etc) and email recipient
- [ ] Tool handles API errors gracefully and logs failures

### Out of Scope

- Config file-based category management — CLI parameters only
- Multiple categories per run — one category per command invocation (can batch manually)
- Real-time streaming of arXiv updates — daily snapshots only
- Web UI or dashboard — CLI-only interface
- OAuth or token management UI — users manage API keys via environment variables
- Persistent database — stateless, file-based outputs only

## Context

**Why this exists:** Research teams waste time manually checking arXiv for papers in their field. LLMs can quickly summarize abstracts but require manual prompting. Automating this gives researchers a daily digest without cognitive load.

**User segments:** 
- Research labs doing daily literature review
- Individual researchers tracking specific domains (CS, Physics, etc)
- Teams that want to share daily papers via email

**Known technical context:**
- arXiv provides public API (https://arxiv.org/api/) with rate limits
- LLM APIs have costs; users manage own keys
- SMTP for email requires user-provided credentials
- Tool will run on Linux/macOS/Windows with Node.js

## Constraints

- **Language**: Node.js/JavaScript for broad accessibility
- **LLM Access**: Users must provide own API keys (no backend auth required)
- **Execution**: Manual CLI trigger in v1; async scheduling deferred to v2
- **Output**: Markdown is source of truth, not database
- **Email**: Optional feature, not required for v1 completion

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| CLI parameters over config file | Lower friction for one-off runs, users can script easily | — Pending |
| LLM-based summary not rule-based | LLMs capture nuance better than regex/template matching | — Pending |
| Markdown over JSON output | Human-readable, Git-trackable, works in documentation systems | — Pending |
| Local file storage over cloud | No infrastructure dependency, privacy, simplicity | — Pending |
| v1 manual trigger, v2 scheduling | Get core loop working first, prove value before automation | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-04-05 after initialization*
