"""Manual price / FX editing with a daily snapshot upsert."""

from __future__ import annotations

import datetime as dt
from typing import Any

import aiosqlite

from ..auth import utcnow_iso


class PriceValidationError(Exception):
    def __init__(self, errors: dict[str, str]):
        super().__init__("invalid price")
        self.errors = errors


async def get_asset(conn: aiosqlite.Connection, asset_id: int) -> dict[str, Any] | None:
    cursor = await conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,))
    row = await cursor.fetchone()
    return dict(row) if row else None


def _parse_positive(raw: Any, label: str) -> tuple[float | None, str | None]:
    text = "" if raw is None else str(raw).strip()
    if text == "":
        return None, f"{label} is required."
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None, f"{label} must be a number."
    if value <= 0:
        return None, f"{label} must be greater than zero."
    if value > 1_000_000_000:
        return None, f"{label} looks out of range."
    return value, None


async def update_price(
    conn: aiosqlite.Connection, asset_id: int, raw: dict[str, Any]
) -> dict[str, Any]:
    """Persist a new manual price + FX rate and upsert today's snapshot."""
    asset = await get_asset(conn, asset_id)
    if asset is None:
        raise LookupError("asset not found")

    errors: dict[str, str] = {}
    price, price_error = _parse_positive(raw.get("price"), "Price")
    if price_error:
        errors["price"] = price_error
    fx_rate, fx_error = _parse_positive(raw.get("fx_to_usd"), "FX to USD")
    if fx_error:
        errors["fx_to_usd"] = fx_error
    if errors:
        raise PriceValidationError(errors)

    now = utcnow_iso()
    today = dt.date.today().isoformat()
    await conn.execute(
        "UPDATE assets SET current_price = ?, fx_to_usd = ?, updated_at = ? WHERE id = ?",
        (price, fx_rate, now, asset_id),
    )
    await conn.execute(
        "INSERT INTO price_snapshots (asset_id, snapshot_date, price, fx_to_usd)"
        " VALUES (?, ?, ?, ?)"
        " ON CONFLICT(asset_id, snapshot_date)"
        " DO UPDATE SET price = excluded.price, fx_to_usd = excluded.fx_to_usd",
        (asset_id, today, price, fx_rate),
    )
    await conn.commit()
    return await get_asset(conn, asset_id) or asset


async def list_assets(conn: aiosqlite.Connection) -> list[dict[str, Any]]:
    cursor = await conn.execute("SELECT * FROM assets ORDER BY asset_class, symbol")
    return [dict(row) for row in await cursor.fetchall()]
