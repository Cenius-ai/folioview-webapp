"""Dashboard page plus summary / performance / allocation APIs."""

from __future__ import annotations

from sanic import Blueprint, Request
from sanic.response import HTTPResponse, json as json_response, redirect

from .. import config
from ..db import db
from ..services import activities as activity_service
from ..services import portfolio
from ..web import api_guard, render

bp = Blueprint("dashboard", url_prefix="/")
api = Blueprint("dashboard_api", url_prefix="/api/dashboard")


@bp.get("/dashboard")
async def dashboard(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/dashboard", status=302)
    user = request.ctx.user
    user_id = int(user["id"])
    async with db() as conn:
        summary = await portfolio.summary_payload(conn, user_id)
        series = await portfolio.performance_series(conn, user_id, config.PERFORMANCE_DAYS)
        allocation = await portfolio.allocation_payload(conn, user_id)
        ledger = await activity_service.load_ledger(conn, user_id)
    recent = [activity_service.activity_display(row) for row in ledger[:6]]
    return render(
        request,
        "dashboard.html",
        active_nav="dashboard",
        page_title="Dashboard",
        summary=summary,
        series=series,
        allocation=allocation,
        recent=recent,
    )


@api.get("/summary")
@api_guard
async def summary(request: Request) -> HTTPResponse:
    user = request.ctx.user
    async with db() as conn:
        payload = await portfolio.summary_payload(conn, int(user["id"]))
    return json_response(payload)


@api.get("/performance")
@api_guard
async def performance(request: Request) -> HTTPResponse:
    user = request.ctx.user
    async with db() as conn:
        series = await portfolio.performance_series(
            conn, int(user["id"]), config.PERFORMANCE_DAYS
        )
    return json_response({"days": len(series), "series": series})


@api.get("/allocation")
@api_guard
async def allocation(request: Request) -> HTTPResponse:
    user = request.ctx.user
    async with db() as conn:
        payload = await portfolio.allocation_payload(conn, int(user["id"]))
    return json_response(payload)
