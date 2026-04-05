"""Central configuration loader. Reads .env then falls back to environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_project_root = Path(__file__).parent.parent
load_dotenv(_project_root / ".env", override=False)


@dataclass
class LLMConfig:
    """LLM configuration from environment variables."""

    ALLOWED_LANGUAGES = {"zh": "Chinese", "en": "English"}

    base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    api_key: str = os.getenv("LLM_API_KEY", "")
    model: str = os.getenv("LLM_MODEL", "claude-3-haiku")
    max_cost_per_paper: float = float(os.getenv("LLM_MAX_COST_PER_PAPER", "0.01"))
    max_concurrent: int = int(os.getenv("LLM_MAX_CONCURRENT", "5"))
    summary_language: str = os.getenv("SUMMARY_LANGUAGE", "zh")

    def __post_init__(self):
        """Validate configuration values."""
        if self.summary_language not in self.ALLOWED_LANGUAGES:
            raise ValueError(
                f"Invalid summary_language '{self.summary_language}'. "
                f"Allowed values: {', '.join(self.ALLOWED_LANGUAGES.keys())}"
            )
