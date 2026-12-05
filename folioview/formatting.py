"""Presentation helpers shared by templates and JSON payloads."""

from __future__ import annotations

import datetime as dt
from typing import Any

_MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def usd(value: Any, decimals: int = 2) -> str:
    """``$12,345.67`` — never renders ``nan``/``None``."""
    number = _safe_float(value)
    if number is None:
        return "\u2014"
    sign = "-" if number < 0 else ""
    return f"{sign}${abs(number):,.{decimals}f}"


def signed_usd(value: Any, decimals: int = 2) -> str:
    number = _safe_float(value)
    if number is None:
        return "\u2014"
    sign = "+" if number >= 0 else "-"
    return f"{sign}${abs(number):,.{decimals}f}"


def money(value: Any, currency: str = "USD", decimals: int = 2) -> str:
    number = _safe_float(value)
    if number is None:
        return "\u2014"
    prefix = {"USD": "$", "EUR": "\u20ac", "GBP": "\u00a3"}.get(currency, f"{currency} ")
    sign = "-" if number < 0 else ""
    return f"{sign}{prefix}{abs(number):,.{decimals}f}"


def number(value: Any, decimals: int = 2) -> str:
    num = _safe_float(value)
    if num is None:
        return "\u2014"
    return f"{num:,.{decimals}f}"


def shares(value: Any) -> str:
    num = _safe_float(value)
    if num is None:
        return "\u2014"
    if abs(num - round(num)) < 1e-6:
        return f"{int(round(num)):,}"
    return f"{num:,.3f}".rstrip("0").rstrip(".")


def percent(value: Any, decimals: int = 1) -> str:
    num = _safe_float(value)
    if num is None:
        return "\u2014"
    return f"{num * 100:,.{decimals}f}%"


def signed_percent(value: Any, decimals: int = 1) -> str:
    num = _safe_float(value)
    if num is None:
        return "\u2014"
    sign = "+" if num >= 0 else "-"
    return f"{sign}{abs(num) * 100:,.{decimals}f}%"


def _parse_date(value: Any) -> dt.date | None:
    if isinstance(value, dt.date):
        return value
    if not value:
        return None
    text = str(value)
    try:
        return dt.date.fromisoformat(text[:10])
    except ValueError:
        return None


def human_date(value: Any) -> str:
    parsed = _parse_date(value)
    if parsed is None:
        return "\u2014"
    return f"{parsed.day} {_MONTHS[parsed.month - 1]} {parsed.year}"


def human_datetime(value: Any) -> str:
    if not value:
        return "\u2014"
    text = str(value).replace("T", " ").replace("Z", "")
    parsed = _parse_date(text)
    if parsed is None:
        return "\u2014"
    clock = text[11:16] if len(text) >= 16 else ""
    base = f"{parsed.day} {_MONTHS[parsed.month - 1]} {parsed.year}"
    return f"{base}, {clock}" if clock else base


def relative_day(value: Any) -> str:
    """Humanised date: Today / Yesterday / N days ago / absolute date."""
    parsed = _parse_date(value)
    if parsed is None:
        return "\u2014"
    delta = (dt.date.today() - parsed).days
    if delta <= 0:
        return "Today" if delta == 0 else f"In {abs(delta)} days"
    if delta == 1:
        return "Yesterday"
    if delta < 30:
        return f"{delta} days ago"
    return human_date(parsed)
