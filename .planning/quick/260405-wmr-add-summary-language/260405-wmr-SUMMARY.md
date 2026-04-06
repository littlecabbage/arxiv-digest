---
phase: 260405-wmr
plan: 01
subsystem: llm-summarization
tags: [config, cli, i18n, language-support]
dependency_graph:
  requires: [phase-2-llm-client]
  provides: [configurable-summary-language]
  affects: [digest-command, llm-client]
tech_stack:
  added: []
  patterns: [env-var-config, cli-option-override, dynamic-prompt-generation]
key_files:
  created: []
  modified:
    - src/config.py
    - src/cli.py
    - src/llm/client.py
    - .env.example
decisions:
  - Default summary language is Chinese (zh) via SUMMARY_LANGUAGE env var
  - CLI --language option overrides environment variable
  - Only zh and en supported initially (validated in config)
  - Language instruction appended to system prompt, user prompt unchanged
metrics:
  duration_minutes: 2
  completed_date: "2026-04-05"
  tasks_completed: 3
  files_modified: 4
  commits: 3
---

# Quick Task 260405-wmr: Add Summary Language Configuration

**One-liner:** Configurable summary language (zh/en) via env var and CLI option with dynamic LLM prompt generation

## Overview

Added support for configurable summary language to allow users to choose between Chinese and English summaries. The implementation includes environment variable configuration, CLI option override, and dynamic system prompt generation based on the selected language.

## Tasks Completed

### Task 1: Add summary_language config field
**Commit:** a43ea81  
**Files:** src/config.py, .env.example

- Added `summary_language` field to `LLMConfig` dataclass with default "zh" from `SUMMARY_LANGUAGE` env var
- Added `ALLOWED_LANGUAGES` class constant with zh/en mapping
- Implemented `__post_init__` validation to reject invalid language codes
- Documented `SUMMARY_LANGUAGE` option in .env.example

### Task 2: Add --language CLI option
**Commit:** de9905c  
**Files:** src/cli.py

- Added `-l/--language` option to digest command with `click.Choice(["zh", "en"])`
- Passed language parameter through to `_digest_async`
- Applied language override to config when CLI option provided
- Added language display in startup message showing selected language name

### Task 3: Dynamic system prompt based on language config
**Commit:** c671eab  
**Files:** src/llm/client.py

- Created `_build_summary_system_prompt(language)` helper function
- Appends language-specific instruction to base system prompt
- Stored `self.language` in `LLMClient.__init__` from config
- Updated `summarize()` to use dynamic prompt instead of hardcoded constant
- Preserved `SUMMARY_USER_PROMPT` structure unchanged per requirements

## Deviations from Plan

None - plan executed exactly as written.

## Verification Results

All success criteria met:

- ✓ LLMConfig accepts summary_language with default "zh" from environment
- ✓ Invalid language values rejected with clear error message
- ✓ CLI digest command has --language option (zh/en)
- ✓ CLI option overrides environment variable when provided
- ✓ System prompt includes language instruction matching config
- ✓ SUMMARY_USER_PROMPT structure unchanged
- ✓ .env.example documents SUMMARY_LANGUAGE option

## Implementation Notes

**Configuration Flow:**
1. Environment variable `SUMMARY_LANGUAGE` sets default (defaults to "zh")
2. CLI `--language` option overrides env var if provided
3. Config validation ensures only zh/en allowed
4. LLMClient reads language from config and builds dynamic prompt

**Language Instruction Approach:**
- Base system prompt remains unchanged
- Language-specific instruction appended: "Write the summary in Chinese." or "Write the summary in English."
- User prompt structure preserved (only summary content localized, not field names)

**Design Decisions:**
- Used `click.Choice` for CLI validation (prevents invalid input at CLI level)
- Used `__post_init__` for config validation (catches invalid env var values)
- Made CLI option default `None` to distinguish "not provided" from explicit choice
- Stored language in LLMClient instance for easy access in summarize()

## Self-Check: PASSED

**Files created/modified:**
- ✓ src/config.py exists and modified
- ✓ src/cli.py exists and modified
- ✓ src/llm/client.py exists and modified
- ✓ .env.example exists and modified

**Commits verified:**
- ✓ a43ea81 exists (Task 1)
- ✓ de9905c exists (Task 2)
- ✓ c671eab exists (Task 3)
