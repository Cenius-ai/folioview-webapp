"""Windowed in-process throttle for failed sign-in attempts.

Single-process deployment, so a bounded dictionary is the right store: it counts
*failures* only (a successful sign-in clears the window) and evicts closed
windows so memory cannot grow without limit.
"""

from __future__ import annotations

import time

WINDOW_SECONDS = 60
MAX_FAILURES = 10

_failures: dict[tuple[str, int], int] = {}


def _window(now: float) -> int:
    return int(now // WINDOW_SECONDS)


def _evict(current_window: int) -> None:
    for key in [key for key in _failures if key[1] != current_window]:
        del _failures[key]


def is_blocked(key: str) -> bool:
    window = _window(time.time())
    return _failures.get((key, window), 0) >= MAX_FAILURES


def record_failure(key: str) -> None:
    window = _window(time.time())
    _evict(window)
    slot = (key, window)
    _failures[slot] = _failures.get(slot, 0) + 1


def clear(key: str) -> None:
    window = _window(time.time())
    _failures.pop((key, window), None)


def retry_after() -> int:
    return WINDOW_SECONDS - int(time.time() % WINDOW_SECONDS)


def client_key(request) -> str:
    """Per-client + per-identity key: one noisy account cannot lock the site."""
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.remote_addr or "local")
    return f"{ip}:{request.form.get('email', '') if request.form else ''}".lower()
