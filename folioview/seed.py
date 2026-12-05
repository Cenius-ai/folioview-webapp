"""Idempotent demo seed.

Creates the standard demo login, a second plan-specified demo login, two
accounts per user, a symbol catalogue across USD/EUR/GBP, 120 days of daily
price snapshots and a realistic buy/sell/dividend ledger. Safe to run any
number of times: users, assets, snapshots and activities are all guarded.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import random
from typing import Any

import aiosqlite

from . import auth, config
from .db import db, init_schema

# symbol, name, asset_class, sector, currency, price, fx_to_usd
ASSETS: tuple[tuple[str, str, str, str, str, float, float], ...] = (
    ("AAPL", "Apple Inc.", "Stock", "Technology", "USD", 232.15, 1.00),
    ("MSFT", "Microsoft Corporation", "Stock", "Technology", "USD", 415.60, 1.00),
    ("NVDA", "NVIDIA Corporation", "Stock", "Technology", "USD", 128.35, 1.00),
    ("JPM", "JPMorgan Chase & Co.", "Stock", "Financials", "USD", 205.40, 1.00),
    ("JNJ", "Johnson & Johnson", "Stock", "Healthcare", "USD", 158.20, 1.00),
    ("XOM", "Exxon Mobil Corporation", "Stock", "Energy", "USD", 112.75, 1.00),
    ("VTI", "Vanguard Total Stock Market ETF", "ETF", "Broad Market", "USD", 268.45, 1.00),
    ("VXUS", "Vanguard Total International Stock ETF", "ETF", "International Equity", "USD", 59.30, 1.00),
    ("IEF", "iShares 7-10 Year Treasury Bond ETF", "Bond", "Government Bonds", "USD", 95.10, 1.00),
    ("VWCE", "Vanguard FTSE All-World UCITS ETF", "ETF", "Global Equity", "EUR", 118.60, 1.08),
    ("ASML", "ASML Holding N.V.", "Stock", "Technology", "EUR", 745.30, 1.08),
    ("IGLT", "iShares Core UK Gilts UCITS ETF", "Bond", "Government Bonds", "GBP", 8.62, 1.27),
    ("SHEL", "Shell plc", "Stock", "Energy", "GBP", 27.85, 1.27),
)

SNAPSHOT_DAYS = 120
ACTIVITY_DAYS_SPAN = 120

# days_ago, account index, symbol, type, quantity, unit price, fee, note
LEDGER: tuple[tuple[int, int, str, str, float, float, float, str | None], ...] = (
    (118, 0, "AAPL", "BUY", 40, 198.40, 1.00, "Opening position"),
    (112, 1, "VTI", "BUY", 25, 241.10, 0.00, "Core index allocation"),
    (104, 0, "MSFT", "BUY", 12, 372.50, 1.00, None),
    (97, 0, "VWCE", "BUY", 40, 104.20, 4.50, "Euro-denominated global ETF"),
    (90, 1, "IEF", "BUY", 80, 93.40, 0.00, "Duration ballast"),
    (84, 0, "AAPL", "DIVIDEND", 40, 0.25, 0.00, "Quarterly dividend"),
    (75, 0, "ASML", "BUY", 3, 688.00, 2.50, "Semicap thesis"),
    (68, 0, "NVDA", "BUY", 30, 96.80, 1.00, None),
    (60, 0, "MSFT", "SELL", 4, 402.10, 1.00, "Trimmed after a strong run"),
    (54, 1, "JPM", "BUY", 18, 188.90, 1.00, "Rate-sensitive value"),
    (47, 1, "VTI", "DIVIDEND", 25, 0.94, 0.00, None),
    (40, 0, "SHEL", "BUY", 60, 26.10, 3.20, "Sterling energy exposure"),
    (33, 0, "JNJ", "BUY", 14, 149.60, 1.00, "Defensive healthcare"),
    (26, 0, "MSFT", "DIVIDEND", 8, 0.75, 0.00, None),
    (21, 1, "IGLT", "BUY", 300, 8.35, 2.00, "Gilt ladder"),
    (15, 0, "NVDA", "SELL", 10, 118.40, 1.00, "Partial profit taking"),
    (9, 1, "JPM", "DIVIDEND", 18, 1.05, 0.00, None),
    (4, 1, "VXUS", "BUY", 50, 57.90, 0.00, "International diversification"),
    (1, 0, "SHEL", "DIVIDEND", 60, 0.34, 0.00, "Interim dividend"),
)


def _iso_date(days_ago: int) -> str:
    return (dt.date.today() - dt.timedelta(days=days_ago)).isoformat()


def _snapshot_series(current_price: float, symbol: str) -> list[float]:
    """Deterministic backwards random walk ending exactly at the current price."""
    rng = random.Random(f"folioview::{symbol}")
    series = [current_price]
    for _ in range(SNAPSHOT_DAYS - 1):
        drift = 1 + rng.uniform(-0.0115, 0.0115)
        series.append(series[-1] / drift)
    series.reverse()
    return series


async def _ensure_user(conn: aiosqlite.Connection, email: str, name: str, password: str) -> int:
    row = await auth.find_user_by_email(conn, email)
    if row is not None:
        return int(row["id"])
    user_id = await auth.create_user(conn, email=email, display_name=name, password=password)
    await conn.commit()
    return user_id


async def _ensure_assets(conn: aiosqlite.Connection) -> dict[str, int]:
    now = auth.utcnow_iso()
    for symbol, name, asset_class, sector, currency, price, fx_rate in ASSETS:
        await conn.execute(
            "INSERT INTO assets (symbol, name, asset_class, sector, currency, current_price,"
            " fx_to_usd, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(symbol) DO NOTHING",
            (symbol, name, asset_class, sector, currency, price, fx_rate, now),
        )
    await conn.commit()
    cursor = await conn.execute("SELECT id, symbol FROM assets")
    return {row["symbol"]: int(row["id"]) for row in await cursor.fetchall()}


async def _ensure_snapshots(conn: aiosqlite.Connection) -> int:
    cursor = await conn.execute("SELECT id, symbol, current_price, fx_to_usd FROM assets")
    assets = [dict(row) for row in await cursor.fetchall()]
    inserted = 0
    for asset in assets:
        prices = _snapshot_series(float(asset["current_price"]), asset["symbol"])
        for offset, price in enumerate(prices):
            days_ago = SNAPSHOT_DAYS - 1 - offset
            cursor = await conn.execute(
                "INSERT INTO price_snapshots (asset_id, snapshot_date, price, fx_to_usd)"
                " VALUES (?, ?, ?, ?) ON CONFLICT(asset_id, snapshot_date) DO NOTHING",
                (asset["id"], _iso_date(days_ago), round(price, 4), float(asset["fx_to_usd"])),
            )
            inserted += cursor.rowcount
    await conn.commit()
    return inserted


async def _ensure_accounts(conn: aiosqlite.Connection, user_id: int) -> list[int]:
    await auth.create_default_accounts(conn, user_id)
    await conn.commit()
    cursor = await conn.execute(
        "SELECT id FROM accounts WHERE user_id = ? ORDER BY id", (user_id,)
    )
    return [int(row["id"]) for row in await cursor.fetchall()]


async def _ensure_ledger(
    conn: aiosqlite.Connection, user_id: int, account_ids: list[int], asset_ids: dict[str, int]
) -> int:
    cursor = await conn.execute(
        "SELECT COUNT(*) AS total FROM activities WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    if row is not None and int(row["total"]) > 0:
        return 0

    now = auth.utcnow_iso()
    inserted = 0
    for days_ago, account_index, symbol, kind, quantity, price, fee, note in LEDGER:
        account_id = account_ids[min(account_index, len(account_ids) - 1)]
        asset_id = asset_ids[symbol]
        await conn.execute(
            "INSERT INTO activities (user_id, account_id, asset_id, type, trade_date, quantity,"
            " unit_price, fee, note, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user_id,
                account_id,
                asset_id,
                kind,
                _iso_date(days_ago),
                quantity,
                price,
                fee,
                note,
                now,
                now,
            ),
        )
        inserted += 1
    await conn.commit()
    return inserted


async def seed_all(conn: aiosqlite.Connection) -> dict[str, Any]:
    demo_user_id = await _ensure_user(
        conn, config.DEMO_EMAIL, config.DEMO_DISPLAY_NAME, config.DEMO_PASSWORD
    )
    plan_user_id = await _ensure_user(
        conn, config.PLAN_DEMO_EMAIL, config.PLAN_DEMO_DISPLAY_NAME, config.PLAN_DEMO_PASSWORD
    )
    asset_ids = await _ensure_assets(conn)
    snapshots = await _ensure_snapshots(conn)
    demo_accounts = await _ensure_accounts(conn, demo_user_id)
    plan_accounts = await _ensure_accounts(conn, plan_user_id)
    demo_activities = await _ensure_ledger(conn, demo_user_id, demo_accounts, asset_ids)
    plan_activities = await _ensure_ledger(conn, plan_user_id, plan_accounts, asset_ids)
    return {
        "users": 2,
        "assets": len(asset_ids),
        "snapshots_inserted": snapshots,
        "activities_inserted": demo_activities + plan_activities,
    }


async def run_seed() -> dict[str, Any]:
    await init_schema()
    async with db() as conn:
        return await seed_all(conn)


async def main() -> None:
    counts = await run_seed()
    print(
        "Folioview seed complete:"
        f" {counts['users']} demo users, {counts['assets']} symbols,"
        f" {counts['snapshots_inserted']} new price snapshots,"
        f" {counts['activities_inserted']} new activities."
    )


if __name__ == "__main__":
    asyncio.run(main())
