"""Configuration management via dotenv."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root or current directory
_env_path = Path(__file__).parent.parent / ".env"
if _env_path.exists():
    load_dotenv(_env_path)
else:
    load_dotenv()


def get_api_key() -> str:
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key:
        raise ValueError(
            "ANTHROPIC_API_KEY not set. Copy .env.example to .env and add your key."
        )
    return key


def get_claude_model() -> str:
    return os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")


def get_obsidian_vault() -> str:
    return os.getenv("OBSIDIAN_VAULT_PATH", "")
