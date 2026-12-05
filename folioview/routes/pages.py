"""Front door and health check."""

from __future__ import annotations

from sanic import Blueprint, Request
from sanic.response import HTTPResponse, json as json_response, redirect

bp = Blueprint("root", url_prefix="/")


@bp.get("/")
async def index(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None) is None:
        return redirect("/login", status=302)
    return redirect("/dashboard", status=302)


@bp.get("/health")
async def health(request: Request) -> HTTPResponse:
    return json_response({"status": "ok", "service": "folioview"})
