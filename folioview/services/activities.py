"""Activity validation and persistence (the ledger is the source of truth)."""

from __future__ import annotations

import datetime as dt
from typing import Any

import aiosqlite

from ..auth import utcnow_iso
from ..models import ACTIVITY_TYPES, EPSILON
from .portfolio import load_accounts, load_activities, load_assets, position_map


class ValidationFailure(Exception):
    """Raised when a submitted activity fails server-side validation."""

    def __init__(self, errors: dict[str, str], values: dict[str, Any] | None = None):
        super().__init__("invalid activity")
        self.errors = errors
        self.values = values or {}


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
    return value, None


def _parse_fee(raw: Any) -> tuple[float | None, str | None]:
    text = "" if raw is None else str(raw).strip()
    if text == "":
        return 0.0, None
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None, "Fee must be a number."
    if value < 0:
        return None, "Fee cannot be negative."
    if value > 1_000_000:
        return None, "Fee is unrealistically large."
    return value, None


def _parse_trade_date(raw: Any) -> tuple[str | None, str | None]:
    text = "" if raw is None else str(raw).strip()
    if text == "":
        return None, "Date is required."
    try:
        parsed = dt.date.fromisoformat(text[:10])
    except ValueError:
        return None, "Enter a valid date (YYYY-MM-DD)."
    if parsed.year < 1900:
        return None, "Enter a valid date (YYYY-MM-DD)."
    if parsed > dt.date.today():
        return None, "Date cannot be in the future."
    return parsed.isoformat(), None


def _position_for(activities: list[dict[str, Any]], account_id: int, asset_id: int) -> float:
    positions = position_map(
        a for a in activities if int(a["account_id"]) == account_id and int(a["asset_id"]) == asset_id
    )
    slot = positions.get((account_id, asset_id))
    return float(slot["quantity"]) if slot else 0.0


async def validate_activity(
    conn: aiosqlite.Connection,
    user_id: int,
    raw: dict[str, Any],
    *,
    activity_id: int | None = None,
) -> dict[str, Any]:
    """Validate a submitted activity and return a clean payload.

    Raises :class:`ValidationFailure` with per-field messages when anything is
    off — the ledger is only ever written from a clean payload.
    """
    errors: dict[str, str] = {}
    accounts = await load_accounts(conn, user_id)
    accounts_by_id = {int(row["id"]): row for row in accounts}
    assets = await load_assets(conn)
    assets_by_id = {int(row["id"]): row for row in assets}

    activity_type = str(raw.get("type") or "BUY").strip().upper()
    if activity_type not in ACTIVITY_TYPES:
        errors["type"] = "Choose buy, sell or dividend."

    trade_date, date_error = _parse_trade_date(raw.get("trade_date"))
    if date_error:
        errors["trade_date"] = date_error

    account_id: int | None = None
    raw_account = str(raw.get("account_id") or "").strip()
    if not raw_account:
        errors["account_id"] = "Choose an account."
    else:
        try:
            account_id = int(raw_account)
        except ValueError:
            errors["account_id"] = "Choose a valid account."
        else:
            if account_id not in accounts_by_id:
                errors["account_id"] = "Choose one of your accounts."

    asset_id: int | None = None
    raw_asset = str(raw.get("asset_id") or "").strip()
    if not raw_asset:
        errors["asset_id"] = "Choose a symbol."
    else:
        try:
            asset_id = int(raw_asset)
        except ValueError:
            errors["asset_id"] = "Choose a valid symbol."
        else:
            if asset_id not in assets_by_id:
                errors["asset_id"] = "Choose a symbol from the price table."

    quantity, quantity_error = _parse_positive(raw.get("quantity"), "Quantity")
    if quantity_error:
        errors["quantity"] = quantity_error

    unit_price, price_error = _parse_positive(raw.get("unit_price"), "Unit price")
    if price_error:
        errors["unit_price"] = price_error

    fee, fee_error = _parse_fee(raw.get("fee"))
    if fee_error:
        errors["fee"] = fee_error

    note = str(raw.get("note") or "").strip()
    if len(note) > 280:
        errors["note"] = "Note must be 280 characters or fewer."

    if (
        activity_type == "SELL"
        and not errors
        and account_id is not None
        and asset_id is not None
        and quantity is not None
    ):
        ledger = await load_activities(conn, user_id)
        if activity_id is not None:
            ledger = [row for row in ledger if int(row["id"]) != activity_id]
        held = _position_for(ledger, account_id, asset_id)
        if quantity > held + EPSILON:
            symbol = assets_by_id[asset_id]["symbol"]
            errors["quantity"] = (
                f"Cannot sell {quantity:g} {symbol} — only {held:g} held in this account."
            )

    values = {
        "type": activity_type,
        "trade_date": str(raw.get("trade_date") or "").strip(),
        "account_id": str(raw.get("account_id") or "").strip(),
        "asset_id": str(raw.get("asset_id") or "").strip(),
        "quantity": str(raw.get("quantity") or "").strip(),
        "unit_price": str(raw.get("unit_price") or "").strip(),
        "fee": str(raw.get("fee") or "").strip(),
        "note": note,
    }
    if errors:
        raise ValidationFailure(errors, values)

    return {
        "user_id": user_id,
        "account_id": account_id,
        "asset_id": asset_id,
        "type": activity_type,
        "trade_date": trade_date,
        "quantity": quantity,
        "unit_price": unit_price,
        "fee": fee,
        "note": note or None,
    }


async def create_activity(conn: aiosqlite.Connection, payload: dict[str, Any]) -> int:
    now = utcnow_iso()
    cursor = await conn.execute(
        "INSERT INTO activities"
        " (user_id, account_id, asset_id, type, trade_date, quantity, unit_price, fee, note,"
        "  created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            payload["user_id"],
            payload["account_id"],
            payload["asset_id"],
            payload["type"],
            payload["trade_date"],
            payload["quantity"],
            payload["unit_price"],
            payload["fee"],
            payload["note"],
            now,
            now,
        ),
    )
    await conn.commit()
    return int(cursor.lastrowid)


async def update_activity(
    conn: aiosqlite.Connection, activity_id: int, payload: dict[str, Any]
) -> None:
    await conn.execute(
        "UPDATE activities SET account_id = ?, asset_id = ?, type = ?, trade_date = ?,"
        " quantity = ?, unit_price = ?, fee = ?, note = ?, updated_at = ?"
        " WHERE id = ? AND user_id = ?",
        (
            payload["account_id"],
            payload["asset_id"],
            payload["type"],
            payload["trade_date"],
            payload["quantity"],
            payload["unit_price"],
            payload["fee"],
            payload["note"],
            utcnow_iso(),
            activity_id,
            payload["user_id"],
        ),
    )
    await conn.commit()


async def delete_activity(conn: aiosqlite.Connection, activity_id: int, user_id: int) -> bool:
    cursor = await conn.execute(
        "DELETE FROM activities WHERE id = ? AND user_id = ?", (activity_id, user_id)
    )
    await conn.commit()
    return cursor.rowcount > 0


async def get_activity(
    conn: aiosqlite.Connection, activity_id: int, user_id: int
) -> dict[str, Any] | None:
    cursor = await conn.execute(
        "SELECT a.*, s.symbol AS symbol, s.name AS asset_name, ac.name AS account_name"
        " FROM activities a"
        " JOIN assets s ON s.id = a.asset_id"
        " JOIN accounts ac ON ac.id = a.account_id"
        " WHERE a.id = ? AND a.user_id = ?",
        (activity_id, user_id),
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


def activity_display(row: dict[str, Any]) -> dict[str, Any]:
    """Enrich a ledger row with the derived cash impact shown in the UI."""
    quantity = float(row["quantity"])
    price = float(row["unit_price"])
    fee = float(row["fee"])
    gross = quantity * price
    if row["type"] == "BUY":
        cash_impact = -(gross + fee)
    elif row["type"] == "SELL":
        cash_impact = gross - fee
    else:
        cash_impact = gross - fee
    enriched = dict(row)
    enriched["cash_impact"] = cash_impact
    enriched["gross_value"] = gross
    return enriched


async def load_ledger(conn: aiosqlite.Connection, user_id: int) -> list[dict[str, Any]]:
    """All ledger rows for a user, newest first (joined with symbol/account)."""
    return await load_activities(conn, user_id)
