"""Editable price / FX table page plus the assets API."""

from __future__ import annotations

from sanic import Blueprint, Request
from sanic.response import HTTPResponse, json as json_response, redirect

from ..db import db
from ..services import prices as price_service
from ..web import api_error, api_guard, csrf_failure, csrf_valid, render

bp = Blueprint("prices", url_prefix="/")
api = Blueprint("assets_api", url_prefix="/api/assets")


async def _render_prices(
    request: Request,
    *,
    status: int = 200,
    row_errors: dict[int, dict[str, str]] | None = None,
    draft: dict[int, dict[str, str]] | None = None,
) -> HTTPResponse:
    async with db() as conn:
        assets = await price_service.list_assets(conn)
    grouped: dict[str, list[dict]] = {}
    for asset in assets:
        grouped.setdefault(asset["asset_class"], []).append(asset)
    return render(
        request,
        "prices.html",
        status=status,
        active_nav="prices",
        page_title="Prices",
        assets=assets,
        grouped=grouped,
        row_errors=row_errors or {},
        draft=draft or {},
    )


@bp.get("/prices")
async def prices_page(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/prices", status=302)
    return await _render_prices(request)


@bp.post("/prices/<asset_id:int>")
async def price_save(request: Request, asset_id: int) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login?next=/prices", status=302)
    if not csrf_valid(request):
        return csrf_failure()
    raw = request.form
    async with db() as conn:
        try:
            await price_service.update_price(conn, asset_id, raw)
        except LookupError:
            return render(
                request,
                "not_found.html",
                status=404,
                active_nav="prices",
                page_title="Symbol not found",
                message="That symbol is not in the price table.",
            )
        except price_service.PriceValidationError as failure:
            return await _render_prices(
                request,
                status=400,
                row_errors={asset_id: failure.errors},
                draft={asset_id: {"price": str(raw.get("price", "")), "fx_to_usd": str(raw.get("fx_to_usd", ""))}},
            )
    return redirect("/prices?flash=price-saved", status=302)


@api.get("/")
@api_guard
async def api_assets(request: Request) -> HTTPResponse:
    async with db() as conn:
        assets = await price_service.list_assets(conn)
    return json_response({"assets": assets})


@api.put("/<asset_id:int>/price")
@api_guard
async def api_price_update(request: Request, asset_id: int) -> HTTPResponse:
    if not csrf_valid(request):
        return json_response({"error": "invalid or missing CSRF token"}, status=403)
    payload = request.json if isinstance(request.json, dict) else {}
    async with db() as conn:
        try:
            asset = await price_service.update_price(conn, asset_id, payload)
        except LookupError:
            return json_response({"error": "asset not found"}, status=404)
        except price_service.PriceValidationError as failure:
            return api_error(failure.errors)
    return json_response({"asset": asset})
