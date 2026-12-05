"""Default-account listing API."""

from __future__ import annotations

from sanic import Blueprint, Request
from sanic.response import HTTPResponse, json as json_response

from ..db import db
from ..services import portfolio
from ..web import api_guard

bp = Blueprint("accounts_api", url_prefix="/api/accounts")


@bp.get("/")
@api_guard
async def list_accounts(request: Request) -> HTTPResponse:
    user = request.ctx.user
    async with db() as conn:
        accounts = await portfolio.load_accounts(conn, int(user["id"]))
    return json_response({"accounts": accounts})
