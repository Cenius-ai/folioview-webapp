"""Holdings pages (grouped view + per-symbol detail) and the holdings API."""

from __future__ import annotations

from sanic import Blueprint, Request
from sanic.response import HTTPResponse, json as json_response, redirect

from ..db import db
from ..services import activities as activity_service
from ..services import portfolio
from ..web import api_guard, render

bp = Blueprint("holdings", url_prefix="/")
api = Blueprint("holdings_api", url_prefix="/api/holdings")


@bp.get("/holdings")
async def holdings_page(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/holdings", status=302)
    user = request.ctx.user
    async with db() as conn:
        payload = await portfolio.holdings_payload(conn, int(user["id"]))
    return render(
        request,
        "holdings.html",
        active_nav="holdings",
        page_title="Holdings",
        payload=payload,
    )


@bp.get("/holdings/<asset_id:int>")
async def holding_detail(request: Request, asset_id: int) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect(f"/login?next=/holdings/{asset_id}", status=302)
    user = request.ctx.user
    user_id = int(user["id"])
    async with db() as conn:
        payload = await portfolio.holdings_payload(conn, user_id)
        assets = await portfolio.load_assets(conn)
        ledger = await activity_service.load_ledger(conn, user_id)
    asset = next((row for row in assets if int(row["id"]) == asset_id), None)
    if asset is None:
        return render(
            request,
            "not_found.html",
            status=404,
            active_nav="holdings",
            page_title="Symbol not found",
            message="That symbol is not in the price table.",
        )
    positions = [row for row in payload["holdings"] if row["asset_id"] == asset_id]
    history = [
        activity_service.activity_display(row) for row in ledger if int(row["asset_id"]) == asset_id
    ]
    market_value = sum(row["market_value_usd"] for row in positions)
    cost = sum(row["cost_usd"] for row in positions)
    gain = market_value - cost
    weight = (market_value / payload["total_market_value_usd"]) if payload["total_market_value_usd"] else 0.0
    return render(
        request,
        "holding_detail.html",
        active_nav="holdings",
        page_title=f"{asset['symbol']} holding",
        asset=asset,
        positions=positions,
        history=history,
        market_value_usd=market_value,
        cost_usd=cost,
        gain_usd=gain,
        gain_pct=(gain / cost) if cost else 0.0,
        weight=weight,
        total_quantity=sum(row["quantity"] for row in positions),
    )


@api.get("/")
@api_guard
async def holdings_api(request: Request) -> HTTPResponse:
    user = request.ctx.user
    async with db() as conn:
        payload = await portfolio.holdings_payload(conn, int(user["id"]))
    return json_response(payload)
