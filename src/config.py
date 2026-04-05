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

    base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    api_key: str = os.getenv("LLM_API_KEY", "")
    model: str = os.getenv("LLM_MODEL", "claude-3-haiku")
    max_cost_per_paper: float = float(os.getenv("LLM_MAX_COST_PER_PAPER", "0.01"))
    max_concurrent: int = int(os.getenv("LLM_MAX_CONCURRENT", "5"))
