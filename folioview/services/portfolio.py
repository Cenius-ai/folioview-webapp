"""Portfolio math: valuation, holdings derivation, history and allocation.

Holdings are always derived from the activity ledger (never stored) so an edit
to a buy, sell or dividend is immediately authoritative everywhere.
"""

from __future__ import annotations

import bisect
import datetime as dt
from typing import Any, Iterable

import aiosqlite

from ..models import ASSET_CLASS_LABELS, EPSILON


async def load_accounts(conn: aiosqlite.Connection, user_id: int) -> list[dict[str, Any]]:
    cursor = await conn.execute(
        "SELECT * FROM accounts WHERE user_id = ? ORDER BY id", (user_id,)
    )
    return [dict(row) for row in await cursor.fetchall()]


async def load_assets(conn: aiosqlite.Connection) -> list[dict[str, Any]]:
    cursor = await conn.execute("SELECT * FROM assets ORDER BY symbol")
    return [dict(row) for row in await cursor.fetchall()]


async def load_activities(conn: aiosqlite.Connection, user_id: int) -> list[dict[str, Any]]:
    cursor = await conn.execute(
        "SELECT a.*, s.symbol AS symbol, s.name AS asset_name, s.currency AS currency,"
        " s.asset_class AS asset_class, s.sector AS sector,"
        " ac.name AS account_name, ac.type AS account_type"
        " FROM activities a"
        " JOIN assets s ON s.id = a.asset_id"
        " JOIN accounts ac ON ac.id = a.account_id"
        " WHERE a.user_id = ?"
        " ORDER BY a.trade_date DESC, a.id DESC",
        (user_id,),
    )
    return [dict(row) for row in await cursor.fetchall()]


def position_map(activities: Iterable[dict[str, Any]]) -> dict[tuple[int, int], dict[str, float]]:
    """Fold the ledger into ``{(account_id, asset_id): quantity, cost, dividends}``.

    ``cost`` is the remaining cost basis in the asset's own currency (fees on a
    buy are capitalised, fees on a sell reduce proceeds).
    """
    ordered = sorted(activities, key=lambda row: (row["trade_date"], row["id"]))
    positions: dict[tuple[int, int], dict[str, float]] = {}
    for activity in ordered:
        key = (int(activity["account_id"]), int(activity["asset_id"]))
        slot = positions.setdefault(key, {"quantity": 0.0, "cost": 0.0, "dividends": 0.0})
        quantity = float(activity["quantity"])
        price = float(activity["unit_price"])
        fee = float(activity["fee"])
        if activity["type"] == "BUY":
            slot["quantity"] += quantity
            slot["cost"] += quantity * price + fee
        elif activity["type"] == "SELL":
            held = slot["quantity"]
            sold = min(quantity, held) if held > EPSILON else 0.0
            if sold > EPSILON:
                slot["cost"] -= (slot["cost"] / held) * sold
            slot["quantity"] = max(held - quantity, 0.0)
        else:  # DIVIDEND — never changes the share count
            slot["dividends"] += quantity * price - fee
    return positions


def build_holding_rows(
    positions: dict[tuple[int, int], dict[str, float]],
    accounts: list[dict[str, Any]],
    assets: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    accounts_by_id = {int(row["id"]): row for row in accounts}
    assets_by_id = {int(row["id"]): row for row in assets}
    rows: list[dict[str, Any]] = []
    for (account_id, asset_id), slot in positions.items():
        if slot["quantity"] <= EPSILON:
            continue
        asset = assets_by_id.get(asset_id)
        account = accounts_by_id.get(account_id)
        if asset is None or account is None:
            continue
        price = float(asset["current_price"])
        fx = float(asset["fx_to_usd"])
        average_cost = slot["cost"] / slot["quantity"]
        market_value = slot["quantity"] * price * fx
        cost_usd = slot["cost"] * fx
        gain = market_value - cost_usd
        rows.append(
            {
                "asset_id": asset_id,
                "account_id": account_id,
                "symbol": asset["symbol"],
                "name": asset["name"],
                "asset_class": asset["asset_class"],
                "sector": asset["sector"],
                "currency": asset["currency"],
                "account_name": account["name"],
                "quantity": slot["quantity"],
                "average_cost": average_cost,
                "average_cost_usd": average_cost * fx,
                "current_price": price,
                "fx_to_usd": fx,
                "market_value_usd": market_value,
                "cost_usd": cost_usd,
                "gain_usd": gain,
                "gain_pct": (gain / cost_usd) if cost_usd > EPSILON else 0.0,
                "dividends_usd": slot["dividends"] * fx,
            }
        )
    rows.sort(key=lambda row: row["market_value_usd"], reverse=True)
    total = sum(row["market_value_usd"] for row in rows)
    for row in rows:
        row["weight"] = (row["market_value_usd"] / total) if total > EPSILON else 0.0
    return rows


def _group(rows: list[dict[str, Any]], key: str, labels: dict[str, str] | None = None) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for row in rows:
        raw_key = row[key]
        bucket = buckets.setdefault(
            raw_key,
            {
                "key": raw_key,
                "label": (labels or {}).get(raw_key, raw_key),
                "market_value_usd": 0.0,
                "cost_usd": 0.0,
                "gain_usd": 0.0,
                "holdings": [],
            },
        )
        bucket["market_value_usd"] += row["market_value_usd"]
        bucket["cost_usd"] += row["cost_usd"]
        bucket["gain_usd"] += row["gain_usd"]
        bucket["holdings"].append(row)
    groups = sorted(buckets.values(), key=lambda item: item["market_value_usd"], reverse=True)
    for group in groups:
        group["holdings"].sort(key=lambda row: row["market_value_usd"], reverse=True)
        group["gain_pct"] = (
            group["gain_usd"] / group["cost_usd"] if group["cost_usd"] > EPSILON else 0.0
        )
    return groups


async def holdings_payload(conn: aiosqlite.Connection, user_id: int) -> dict[str, Any]:
    accounts = await load_accounts(conn, user_id)
    assets = await load_assets(conn)
    activities = await load_activities(conn, user_id)
    rows = build_holding_rows(position_map(activities), accounts, assets)
    total_value = sum(row["market_value_usd"] for row in rows)
    total_cost = sum(row["cost_usd"] for row in rows)
    return {
        "holdings": rows,
        "total_market_value_usd": total_value,
        "total_cost_usd": total_cost,
        "total_gain_usd": total_value - total_cost,
        "total_gain_pct": ((total_value - total_cost) / total_cost) if total_cost > EPSILON else 0.0,
        "by_asset_class": _group(rows, "asset_class", ASSET_CLASS_LABELS),
        "by_account": _group(rows, "account_name"),
        "account_count": len(accounts),
        "asset_count": len({row["asset_id"] for row in rows}),
        "position_count": len(rows),
    }


async def summary_payload(conn: aiosqlite.Connection, user_id: int) -> dict[str, Any]:
    accounts = await load_accounts(conn, user_id)
    assets = await load_assets(conn)
    activities = await load_activities(conn, user_id)
    rows = build_holding_rows(position_map(activities), accounts, assets)
    total_value = sum(row["market_value_usd"] for row in rows)
    total_cost = sum(row["cost_usd"] for row in rows)
    dividends = sum(float(a["quantity"]) * float(a["unit_price"]) - float(a["fee"])
                    for a in activities if a["type"] == "DIVIDEND")
    fees_paid = sum(float(a["fee"]) for a in activities)
    return {
        "currency": "USD",
        "net_value_usd": total_value,
        "invested_cost_usd": total_cost,
        "gain_loss_usd": total_value - total_cost,
        "gain_loss_pct": ((total_value - total_cost) / total_cost) if total_cost > EPSILON else 0.0,
        "dividends_usd": dividends,
        "fees_paid_usd": fees_paid,
        "account_count": len(accounts),
        "holding_count": len(rows),
        "asset_count": len({row["asset_id"] for row in rows}),
        "activity_count": len(activities),
        "has_positions": bool(rows),
    }


def _price_lookup(
    snapshots: list[dict[str, Any]],
) -> dict[int, tuple[list[str], list[tuple[float, float]]]]:
    """asset_id -> (sorted dates, [(price, fx)] aligned with dates)."""
    by_asset: dict[int, list[tuple[str, float, float]]] = {}
    for row in snapshots:
        by_asset.setdefault(int(row["asset_id"]), []).append(
            (str(row["snapshot_date"]), float(row["price"]), float(row["fx_to_usd"]))
        )
    lookup: dict[int, tuple[list[str], list[tuple[float, float]]]] = {}
    for asset_id, series in by_asset.items():
        series.sort(key=lambda item: item[0])
        lookup[asset_id] = ([item[0] for item in series], [(item[1], item[2]) for item in series])
    return lookup


def _price_on(
    lookup: dict[int, tuple[list[str], list[tuple[float, float]]]],
    asset: dict[str, Any],
    day: str,
) -> tuple[float, float]:
    entry = lookup.get(int(asset["id"]))
    if not entry:
        return float(asset["current_price"]), float(asset["fx_to_usd"])
    dates, values = entry
    index = bisect.bisect_right(dates, day) - 1
    if index < 0:
        return float(asset["current_price"]), float(asset["fx_to_usd"])
    return values[index]


async def performance_series(
    conn: aiosqlite.Connection,
    user_id: int,
    days: int = 90,
    today: dt.date | None = None,
) -> list[dict[str, Any]]:
    today = today or dt.date.today()
    start = today - dt.timedelta(days=days - 1)
    activities = await load_activities(conn, user_id)
    assets = await load_assets(conn)
    assets_by_id = {int(row["id"]): row for row in assets}
    asset_ids = sorted({int(row["asset_id"]) for row in activities})

    snapshots: list[dict[str, Any]] = []
    if asset_ids:
        placeholders = ", ".join("?" for _ in asset_ids)
        cursor = await conn.execute(
            f"SELECT asset_id, snapshot_date, price, fx_to_usd FROM price_snapshots"
            f" WHERE asset_id IN ({placeholders}) AND snapshot_date <= ?"
            f" ORDER BY snapshot_date",
            (*asset_ids, today.isoformat()),
        )
        snapshots = [dict(row) for row in await cursor.fetchall()]
    lookup = _price_lookup(snapshots)

    ordered = sorted(activities, key=lambda row: (row["trade_date"], row["id"]))
    series: list[dict[str, Any]] = []
    positions: dict[tuple[int, int], dict[str, float]] = {}
    cursor_index = 0
    for offset in range(days):
        day = start + dt.timedelta(days=offset)
        day_key = day.isoformat()
        while cursor_index < len(ordered) and ordered[cursor_index]["trade_date"] <= day_key:
            activity = ordered[cursor_index]
            key = (int(activity["account_id"]), int(activity["asset_id"]))
            slot = positions.setdefault(key, {"quantity": 0.0, "cost": 0.0})
            quantity = float(activity["quantity"])
            price = float(activity["unit_price"])
            fee = float(activity["fee"])
            if activity["type"] == "BUY":
                slot["quantity"] += quantity
                slot["cost"] += quantity * price + fee
            elif activity["type"] == "SELL":
                held = slot["quantity"]
                sold = min(quantity, held) if held > EPSILON else 0.0
                if sold > EPSILON:
                    slot["cost"] -= (slot["cost"] / held) * sold
                slot["quantity"] = max(held - quantity, 0.0)
            cursor_index += 1

        value_usd = 0.0
        invested_usd = 0.0
        for (account_id, asset_id), slot in positions.items():
            if slot["quantity"] <= EPSILON:
                continue
            asset = assets_by_id.get(asset_id)
            if asset is None:
                continue
            price_on_day, fx_on_day = _price_on(lookup, asset, day_key)
            value_usd += slot["quantity"] * price_on_day * fx_on_day
            invested_usd += slot["cost"] * fx_on_day
        series.append(
            {
                "date": day_key,
                "value_usd": round(value_usd, 2),
                "invested_usd": round(invested_usd, 2),
            }
        )
    return series


def allocation_slices(rows: list[dict[str, Any]], field: str) -> dict[str, Any]:
    buckets: dict[str, float] = {}
    for row in rows:
        buckets[row[field]] = buckets.get(row[field], 0.0) + row["market_value_usd"]
    total = sum(buckets.values())
    slices = [
        {
            "label": label,
            "value_usd": value,
            "weight": (value / total) if total > EPSILON else 0.0,
        }
        for label, value in buckets.items()
    ]
    slices.sort(key=lambda item: item["value_usd"], reverse=True)
    return {"total_usd": total, "slices": slices}


async def allocation_payload(conn: aiosqlite.Connection, user_id: int) -> dict[str, Any]:
    accounts = await load_accounts(conn, user_id)
    assets = await load_assets(conn)
    activities = await load_activities(conn, user_id)
    rows = build_holding_rows(position_map(activities), accounts, assets)
    return {
        "sector": allocation_slices(rows, "sector"),
        "currency": allocation_slices(rows, "currency"),
        "asset_class": allocation_slices(rows, "asset_class"),
    }
