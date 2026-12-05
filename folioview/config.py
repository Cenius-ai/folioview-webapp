"""Application configuration.

Every value is read from the environment with a boot-safe default so a fresh
clone runs with no configuration at all. A local ``.env`` file is honoured when
present (never overriding real environment variables).
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
BASE_DIR = PACKAGE_DIR.parent


def _load_dotenv(path: Path) -> None:
    """Populate os.environ from a KEY=VALUE file without overriding real env."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


HOST = os.getenv("HOST", "0.0.0.0")
PORT = _env_int("PORT", 8000)

DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "folioview.db"))

SESSION_COOKIE = "fv_session"
CSRF_COOKIE = "fv_csrf"
SESSION_TTL_DAYS = 30

# Standard demo identity required by the delivery platform (seeded, hashed
# through the same scrypt path login verifies).
DEMO_EMAIL = "cenius@cenius.ai"
DEMO_USERNAME = "cenius"
DEMO_PASSWORD = "cenius"
DEMO_DISPLAY_NAME = "Cenius Demo"

# The plan's own demo account, seeded alongside the platform identity.
PLAN_DEMO_EMAIL = "demo@folioview.app"
PLAN_DEMO_PASSWORD = "demo1234"
PLAN_DEMO_DISPLAY_NAME = "Demo Investor"

DEFAULT_ACCOUNTS = (
    ("Main Brokerage", "BROKERAGE"),
    ("Retirement Account", "RETIREMENT"),
)

PERFORMANCE_DAYS = 90
