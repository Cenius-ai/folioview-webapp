"""Template environment, page guards and shared HTTP helpers."""

from __future__ import annotations

import secrets
from functools import wraps

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sanic import Request
from sanic.exceptions import InvalidUsage
from sanic.response import HTTPResponse, html as html_response, json as json_response

from . import config, formatting

_env = Environment(
    loader=FileSystemLoader(str(config.BASE_DIR / "templates")),
    autoescape=select_autoescape(enabled_extensions=("html", "xml"), default=True),
    trim_blocks=True,
    lstrip_blocks=True,
)
_env.filters["usd"] = formatting.usd
_env.filters["signed_usd"] = formatting.signed_usd
_env.filters["money"] = formatting.money
_env.filters["number"] = formatting.number
_env.filters["shares"] = formatting.shares
_env.filters["percent"] = formatting.percent
_env.filters["signed_percent"] = formatting.signed_percent
_env.filters["human_date"] = formatting.human_date
_env.filters["human_datetime"] = formatting.human_datetime
_env.filters["relative_day"] = formatting.relative_day

_env.globals["product_name"] = "Folioview"
_env.globals["performance_days"] = config.PERFORMANCE_DAYS

FLASHES: dict[str, tuple[str, str]] = {
    "welcome": ("ok", "Welcome to Folioview. Two default accounts are ready for you."),
    "activity-created": ("ok", "Activity recorded — holdings and valuation have been updated."),
    "activity-updated": ("ok", "Activity updated."),
    "activity-deleted": ("ok", "Activity removed from the ledger."),
    "price-saved": ("ok", "Price and FX rate saved. Today's snapshot was refreshed."),
}

NAV_ITEMS = (
    ("dashboard", "/dashboard", "Dashboard"),
    ("holdings", "/holdings", "Holdings"),
    ("activities", "/activities", "Activities"),
    ("prices", "/prices", "Prices"),
)


def flash_for(request: Request) -> tuple[str, str] | None:
    code = request.args.get("flash")
    if not code:
        return None
    return FLASHES.get(code)


def render(
    request: Request,
    template_name: str,
    *,
    status: int = 200,
    active_nav: str | None = None,
    **context: object,
) -> HTTPResponse:
    template = _env.get_template(template_name)
    payload = {
        "request": request,
        "current_user": getattr(request.ctx, "user", None),
        "csrf_token": getattr(request.ctx, "csrf", ""),
        "active_nav": active_nav or "",
        "nav_items": NAV_ITEMS,
        "flash": flash_for(request),
    }
    payload.update(context)
    return html_response(template.render(**payload), status=status)


def safe_next(raw: str | None) -> str:
    """Only allow same-site relative redirect targets."""
    if not raw or not raw.startswith("/") or raw.startswith("//"):
        return "/dashboard"
    return raw


def api_guard(handler):
    """JSON route: fail closed with a 401 for anonymous callers."""

    @wraps(handler)
    async def wrapper(request: Request, *args, **kwargs):
        if getattr(request.ctx, "user", None) is None:
            return json_response({"error": "authentication required"}, status=401)
        return await handler(request, *args, **kwargs)

    return wrapper


def csrf_valid(request: Request) -> bool:
    """Double-submit token: form field / header must match the cookie."""
    cookie_token = request.cookies.get(config.CSRF_COOKIE)
    if not cookie_token:
        return False
    submitted = request.headers.get("x-csrf-token")
    if not submitted:
        content_type = request.content_type or ""
        if "application/json" in content_type:
            try:
                payload = request.json
            except (ValueError, InvalidUsage):
                payload = None
            if isinstance(payload, dict):
                submitted = payload.get("csrf_token")
        elif request.form:
            submitted = request.form.get("csrf_token")
    return bool(submitted) and secrets.compare_digest(str(submitted), cookie_token)


def csrf_failure() -> HTTPResponse:
    return json_response({"error": "invalid or missing CSRF token"}, status=403)


def api_error(errors: dict[str, str], status: int = 400) -> HTTPResponse:
    return json_response({"errors": errors, "error": "validation failed"}, status=status)
