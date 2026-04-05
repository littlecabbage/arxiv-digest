---
phase: 260405-wmr
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - src/config.py
  - src/cli.py
  - src/llm/client.py
  - .env.example
autonomous: true
requirements: []

must_haves:
  truths:
    - "Default summary language is Chinese when no config specified"
    - "CLI --language option overrides environment variable"
    - "LLM summary content uses the configured language"
    - "Invalid language code produces a clear error"
  artifacts:
    - path: "src/config.py"
      provides: "summary_language field in LLMConfig, read from SUMMARY_LANGUAGE env var"
      contains: "summary_language"
    - path: "src/cli.py"
      provides: "--language option on digest command"
      contains: "language"
    - path: "src/llm/client.py"
      provides: "Dynamic system prompt based on language config"
    - path: ".env.example"
      provides: "SUMMARY_LANGUAGE configuration example"
  key_links:
    - from: "src/cli.py"
      to: "src/config.py"
      via: "LLMConfig instantiation with language override"
    - from: "src/llm/client.py"
      to: "LLMConfig"
      via: "config.summary_language used to build system prompt"
---

<objective>
Add configurable summary language support (default Chinese, supports zh/en).
The LLM-generated summary text will be in the configured language while Markdown
structure (headers, field names) stays English.

Purpose: Users can choose summary language without changing the tool output format
Output: Config field, CLI option, dynamic prompt, .env.example
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@/Users/sync/playground/gsd_learning/.planning/quick/260405-wmr-add-summary-language/260405-wmr-CONTEXT.md
@/Users/sync/playground/gsd_learning/src/config.py
@/Users/sync/playground/gsd_learning/src/cli.py
@/Users/sync/playground/gsd_learning/src/llm/client.py

<interfaces>
From src/config.py:
```python
@dataclass
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    max_cost_per_paper: float
    max_concurrent: int
    # NEW: summary_language: str (default "zh")
```

From src/cli.py:
```python
@main.command()
def digest(query, max_results, output, model):
    # NEW: add --language parameter
```

From src/llm/client.py:
```python
SUMMARY_SYSTEM_PROMPT: str  # Currently hardcoded constant
# NEW: function to build system prompt dynamically based on config.language
```
</interfaces>
</context>

<tasks>

<task type="auto">
  <name>Task 1: Add summary_language config field</name>
  <files>src/config.py, .env.example</files>
  <action>
In `src/config.py`:
- Add `summary_language: str = os.getenv("SUMMARY_LANGUAGE", "zh")` to `LLMConfig` dataclass (per CONTEXT.md decision 17: env var default zh)
- Validate allowed values: add a class-level constant `ALLOWED_LANGUAGES = {"zh": "Chinese", "en": "English"}`
- In `__post_init__`, validate `summary_language` is in `ALLOWED_LANGUAGES`, raise `ValueError` if not

In `.env.example`:
- Add `SUMMARY_LANGUAGE=zh # Summary language: zh (Chinese) or en (English)`
  </action>
  <verify>
    <automated>python -c "from src.config import LLMConfig; c = LLMConfig(); assert c.summary_language == 'zh'; print('Default zh OK')"</automated>
  </verify>
  <done>LLMConfig has summary_language field defaulting to "zh", validates allowed values, .env.example documents the option</done>
</task>

<task type="auto">
  <name>Task 2: Add --language CLI option and wire through to digest flow</name>
  <files>src/cli.py</files>
  <action>
In `src/cli.py`:
- Add `--language` / `-l` option to `digest` command with `type=click.Choice(["zh", "en"])`, `default=None` (None means use env var default per CONTEXT.md decision 17)
- Pass `language` parameter to `_digest_async`
- In `_digest_async`, after creating `LLMConfig()`, if `language is not None`, set `config.summary_language = language`; otherwise the env var default from config is used
- Log the selected language in the startup message (e.g., "Summary language: Chinese")
- Do not touch any other digest logic
  </action>
  <verify>
    <automated>python -m src.cli digest --help | grep -A2 "\-l\|--language"</automated>
  </verify>
  <done>digest command accepts --language zh|en, passes to config, env var default used when not specified</done>
</task>

<task type="auto">
  <name>Task 3: Dynamic system prompt based on language config</name>
  <files>src/llm/client.py</files>
  <action>
In `src/llm/client.py`:
- Keep `SUMMARY_SYSTEM_PROMPT` as the base English template (lines 29-32)
- Add a helper function `_build_summary_system_prompt(language: str) -> str` that:
  - Takes base SYSTEM prompt
  - Appends language-specific instruction:
    - zh: `Write the summary in Chinese.`
    - en: (no append, or `Write the summary in English.`)
  - Returns the combined prompt
- In `LLMClient.__init__`, store the language from config: `self.language = (config or LLMConfig()).summary_language`
- In `summarize()`, replace the hardcoded `SUMMARY_SYSTEM_PROMPT` with `_build_summary_system_prompt(self.language)`
- Ensure the SUMMARY_USER_PROMPT remains unchanged (per CONTEXT.md decision 23: only summary content is localized, not the user prompt structure)
  </action>
  <verify>
    <automated>python -c "from src.llm.client import _build_summary_system_prompt; p_zh = _build_summary_system_prompt('zh'); p_en = _build_summary_system_prompt('en'); assert 'Chinese' in p_zh; assert 'English' in p_en or '英语' in p_zh; print('Prompt generation OK')"</automated>
  </verify>
  <done>System prompt dynamically includes language instruction, summarize() uses config.language, user prompt structure preserved</done>
</task>

</tasks>

<verification>
- `python -c "from src.config import LLMConfig; c = LLMConfig(); assert c.summary_language == 'zh'"` confirms default
- `python -c "from src.config import LLMConfig; c = LLMConfig(summary_language='en'); assert c.summary_language == 'en'"` confirms env override
- `python -m src.cli digest --help` shows --language option
- `python -c "from src.llm.client import _build_summary_system_prompt; print(_build_summary_system_prompt('zh'))"` shows Chinese instruction
</verification>

<success_criteria>
- LLMConfig accepts summary_language with default "zh" from environment
- Invalid language values are rejected with clear error
- CLI digest command has --language option (zh/en)
- When --language provided, it overrides environment variable
- System prompt includes language instruction matching config
- SUMMARY_USER_PROMPT structure unchanged
- .env.example documents SUMMARY_LANGUAGE option
</success_criteria>

<output>
After completion, create `.planning/quick/260405-wmr-add-summary-language/260405-wmr-SUMMARY.md`
</output>
