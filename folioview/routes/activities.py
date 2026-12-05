"""Activity ledger pages (list, create, edit, delete) and the activities API."""

from __future__ import annotations

import datetime as dt

from sanic import Blueprint, Request
from sanic.response import HTTPResponse, json as json_response, redirect

from ..db import db
from ..models import ACTIVITY_TYPES
from ..services import activities as activity_service
from ..services import portfolio
from ..web import api_guard, api_error, csrf_failure, csrf_valid, render

bp = Blueprint("activities", url_prefix="/")
api = Blueprint("activities_api", url_prefix="/api/activities")


async def _form_options(conn, user_id: int):
    accounts = await portfolio.load_accounts(conn, user_id)
    assets = await portfolio.load_assets(conn)
    return accounts, assets


def _blank_values(accounts: list[dict], assets: list[dict]) -> dict[str, str]:
    return {
        "type": "BUY",
        "trade_date": dt.date.today().isoformat(),
        "account_id": str(accounts[0]["id"]) if accounts else "",
        "asset_id": str(assets[0]["id"]) if assets else "",
        "quantity": "",
        "unit_price": "",
        "fee": "",
        "note": "",
    }


@bp.get("/activities")
async def activities_page(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/activities", status=302)
    user = request.ctx.user
    async with db() as conn:
        ledger = await activity_service.load_ledger(conn, int(user["id"]))
    rows = [activity_service.activity_display(row) for row in ledger]
    totals = {
        "count": len(rows),
        "fees": sum(float(row["fee"]) for row in rows),
        "buys": sum(1 for row in rows if row["type"] == "BUY"),
        "sells": sum(1 for row in rows if row["type"] == "SELL"),
        "dividends": sum(1 for row in rows if row["type"] == "DIVIDEND"),
    }
    return render(
        request,
        "activities.html",
        active_nav="activities",
        page_title="Activities",
        rows=rows,
        totals=totals,
    )


@bp.get("/activities/new")
async def activity_new_page(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/activities/new", status=302)
    user = request.ctx.user
    async with db() as conn:
        accounts, assets = await _form_options(conn, int(user["id"]))
    return render(
        request,
        "activity_form_page.html",
        active_nav="activities",
        page_title="Add activity",
        accounts=accounts,
        assets=assets,
        values=_blank_values(accounts, assets),
        errors={},
        form_action="/activities/new",
        submit_label="Save activity",
        form_heading="Record a transaction",
        form_note="Buy, sell and dividend entries all post to the same ledger; holdings are derived from it.",
    )


@bp.post("/activities/new")
async def activity_create(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/activities/new", status=302)
    user = request.ctx.user
    user_id = int(user["id"])
    raw = request.form
    if not csrf_valid(request):
        return csrf_failure()
    async with db() as conn:
        accounts, assets = await _form_options(conn, user_id)
        try:
            payload = await activity_service.validate_activity(conn, user_id, raw)
        except activity_service.ValidationFailure as failure:
            return render(
                request,
                "activity_form_page.html",
                status=400,
                active_nav="activities",
                page_title="Add activity",
                accounts=accounts,
                assets=assets,
                values=failure.values,
                errors=failure.errors,
                form_action="/activities/new",
                submit_label="Save activity",
                form_heading="Record a transaction",
                form_note="Buy, sell and dividend entries all post to the same ledger; holdings are derived from it.",
            )
        await activity_service.create_activity(conn, payload)
    return redirect("/activities?flash=activity-created", status=302)


@bp.get("/activities/<activity_id:int>/edit")
async def activity_edit_page(request: Request, activity_id: int) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/activities", status=302)
    user = request.ctx.user
    user_id = int(user["id"])
    async with db() as conn:
        account, assets = await _form_options(conn, user_id)
        record = await activity_service.get_activity(conn, activity_id, user_id)
    if record is None:
        return render(
            request,
            "not_found.html",
            status=404,
            active_nav="activities",
            page_title="Activity not found",
            message="That activity does not exist or belongs to another account.",
        )
    values = {
        "type": record["type"],
        "trade_date": str(record["trade_date"]),
        "account_id": str(record["account_id"]),
        "asset_id": str(record["asset_id"]),
        "quantity": f"{float(record['quantity']):g}",
        "unit_price": f"{float(record['unit_price']):g}",
        "fee": f"{float(record['fee']):g}",
        "note": record["note"] or "",
    }
    return render(
        request,
        "activity_form_page.html",
        active_nav="activities",
        page_title="Edit activity",
        accounts=account,
        assets=assets,
        values=values,
        errors={},
        form_action=f"/activities/{activity_id}/edit",
        submit_label="Save changes",
        form_heading="Edit transaction",
        form_note=f"Editing activity #{activity_id} — holdings and valuation recalculate immediately.",
        activity=record,
    )


@bp.post("/activities/<activity_id:int>/edit")
async def activity_update(request: Request, activity_id: int) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/activities", status=302)
    user = request.ctx.user
    user_id = int(user["id"])
    raw = request.form
    if not csrf_valid(request):
        return csrf_failure()
    async with db() as conn:
        accounts, assets = await _form_options(conn, user_id)
        record = await activity_service.get_activity(conn, activity_id, user_id)
        if record is None:
            return render(
                request,
                "not_found.html",
                status=404,
                active_nav="activities",
                page_title="Activity not found",
                message="That activity does not exist or belongs to another account.",
            )
        try:
            payload = await activity_service.validate_activity(
                conn, user_id, raw, activity_id=activity_id
            )
        except activity_service.ValidationFailure as failure:
            return render(
                request,
                "activity_form_page.html",
                status=400,
                active_nav="activities",
                page_title="Edit activity",
                accounts=accounts,
                assets=assets,
                values=failure.values,
                errors=failure.errors,
                form_action=f"/activities/{activity_id}/edit",
                submit_label="Save changes",
                form_heading="Edit transaction",
                form_note=f"Editing activity #{activity_id} — holdings and valuation recalculate immediately.",
                activity=record,
            )
        await activity_service.update_activity(conn, activity_id, payload)
    return redirect("/activities?flash=activity-updated", status=302)


@bp.post("/activities/<activity_id:int>/delete")
async def activity_delete(request: Request, activity_id: int) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/activities", status=302)
    user = request.ctx.user
    if not csrf_valid(request):
        return csrf_failure()
    async with db() as conn:
        await activity_service.delete_activity(conn, activity_id, int(user["id"]))
    return redirect("/activities?flash=activity-deleted", status=302)


@api.get("/")
@api_guard
async def api_list(request: Request) -> HTTPResponse:
    user = request.ctx.user
    async with db() as conn:
        ledger = await activity_service.load_ledger(conn, int(user["id"]))
    return json_response(
        {"activities": [activity_service.activity_display(row) for row in ledger]}
    )


@api.post("/")
@api_guard
async def api_create(request: Request) -> HTTPResponse:
    if not csrf_valid(request):
        return json_response({"error": "invalid or missing CSRF token"}, status=403)
    user = request.ctx.user
    user_id = int(user["id"])
    payload = request.json if isinstance(request.json, dict) else {}
    async with db() as conn:
        try:
            clean = await activity_service.validate_activity(conn, user_id, payload)
        except activity_service.ValidationFailure as failure:
            return api_error(failure.errors)
        new_id = await activity_service.create_activity(conn, clean)
        record = await activity_service.get_activity(conn, new_id, user_id)
    return json_response({"activity": activity_service.activity_display(record)}, status=201)


@api.put("/<activity_id:int>")
@api_guard
async def api_update(request: Request, activity_id: int) -> HTTPResponse:
    if not csrf_valid(request):
        return json_response({"error": "invalid or missing CSRF token"}, status=403)
    user = request.ctx.user
    user_id = int(user["id"])
    payload = request.json if isinstance(request.json, dict) else {}
    async with db() as conn:
        existing = await activity_service.get_activity(conn, activity_id, user_id)
        if existing is None:
            return json_response({"error": "activity not found"}, status=404)
        try:
            clean = await activity_service.validate_activity(
                conn, user_id, payload, activity_id=activity_id
            )
        except activity_service.ValidationFailure as failure:
            return api_error(failure.errors)
        await activity_service.update_activity(conn, activity_id, clean)
        record = await activity_service.get_activity(conn, activity_id, user_id)
    return json_response({"activity": activity_service.activity_display(record)})


@api.delete("/<activity_id:int>")
@api_guard
async def api_delete(request: Request, activity_id: int) -> HTTPResponse:
    if not csrf_valid(request):
        return json_response({"error": "invalid or missing CSRF token"}, status=403)
    user = request.ctx.user
    async with db() as conn:
        deleted = await activity_service.delete_activity(conn, activity_id, int(user["id"]))
    if not deleted:
        return json_response({"error": "activity not found"}, status=404)
    return json_response({"ok": True, "deleted_id": activity_id})


__all__ = ["bp", "api", "ACTIVITY_TYPES"]
