"""Shared constants and small row helpers used across the service layer."""

from __future__ import annotations

ACTIVITY_TYPES = ("BUY", "SELL", "DIVIDEND")

ASSET_CLASS_LABELS = {
    "Stock": "Stocks",
    "ETF": "ETFs",
    "Bond": "Bonds",
}

EPSILON = 1e-9


