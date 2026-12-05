"""Folioview — investment portfolio tracker.

Run with ``python3 app.py`` (binds 0.0.0.0:$PORT, default 8000).
The schema is created and the demo data seeded on the normal boot path, so a
bare fresh clone boots straight into a populated app.
"""

from __future__ import annotations

import secrets
import sys

from sanic import Request, Sanic
from sanic.exceptions import SanicException
from sanic.log import logger
from sanic.response import HTTPResponse, html as html_response, json as json_response

from folioview import auth as auth_module
from folioview import config, seed
from folioview.db import db, init_schema
from folioview.routes.accounts import bp as accounts_api
from folioview.routes.activities import api as activities_api
from folioview.routes.activities import bp as activities_pages
from folioview.routes.assets import api as assets_api
from folioview.routes.assets import bp as prices_pages
from folioview.routes.auth import api as auth_api
from folioview.routes.auth import pages as auth_pages
from folioview.routes.dashboard import api as dashboard_api
from folioview.routes.dashboard import bp as dashboard_pages
from folioview.routes.holdings import api as holdings_api
from folioview.routes.holdings import bp as holdings_pages
from folioview.routes.pages import bp as root_pages

CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "form-action 'self'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "object-src 'none'"
)

app = Sanic("folioview")
app.config.FALLBACK_ERROR_FORMAT = "json"

for blueprint in (
    root_pages,
    auth_pages,
    dashboard_pages,
    holdings_pages,
    activities_pages,
    prices_pages,
    auth_api,
    accounts_api,
    dashboard_api,
    holdings_api,
    activities_api,
    assets_api,
):
    app.blueprint(blueprint)

app.static("/static", str(config.BASE_DIR / "static"), name="static")


@app.on_request
async def attach_context(request: Request) -> None:
    request.ctx.user = None
    request.ctx.csrf_existing = True
    request.ctx.csrf = request.cookies.get(config.CSRF_COOKIE, "")
    if request.path.startswith("/static/") or request.path == "/health":
        return
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        async with db() as conn:
            request.ctx.user = await auth_module.session_user(conn, token)
    if not request.ctx.csrf:
        request.ctx.csrf = secrets.token_urlsafe(24)
        request.ctx.csrf_existing = False


@app.on_response
async def finalize_response(request: Request, response: HTTPResponse) -> HTTPResponse:
    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "DENY")
    headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    headers.setdefault("Content-Security-Policy", CSP)
    headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if not getattr(request.ctx, "csrf_existing", True) and getattr(request.ctx, "csrf", ""):
        response.add_cookie(
            config.CSRF_COOKIE,
            request.ctx.csrf,
            httponly=False,
            secure=False,  # same-origin double-submit token; previews run over http
            samesite="Lax",
            path="/",
            max_age=24 * 3600,
        )
    return response


@app.exception(SanicException)
async def handle_sanic_exception(request: Request, exception: SanicException) -> HTTPResponse:
    status = exception.status_code
    if request.path.startswith("/api/"):
        message = exception.message if status < 500 else "internal server error"
        return json_response({"error": message}, status=status)
    if status >= 500:
        logger.exception("unhandled error on %s", request.path)
        return html_response(
            "<!doctype html><title>Something went wrong</title>"
            "<h1>Something went wrong</h1><p>Please retry in a moment.</p>"
            "<p><a href=\"/dashboard\">Back to the dashboard</a></p>",
            status=500,
        )
    return html_response(
        f"<!doctype html><title>Not found</title><h1>Not found</h1>"
        f"<p><a href=\"/dashboard\">Back to the dashboard</a></p>",
        status=status,
    )


@app.exception(Exception)
async def handle_unexpected(request: Request, exception: Exception) -> HTTPResponse:
    logger.exception("unhandled error on %s: %s", request.path, exception)
    if request.path.startswith("/api/"):
        return json_response({"error": "internal server error"}, status=500)
    return html_response(
        "<!doctype html><title>Something went wrong</title>"
        "<h1>Something went wrong</h1><p>Please retry in a moment.</p>"
        "<p><a href=\"/dashboard\">Back to the dashboard</a></p>",
        status=500,
    )


@app.before_server_start
async def prepare_database(app: Sanic) -> None:
    await init_schema()
    counts = await seed.run_seed()
    logger.info(
        "Folioview ready: %s symbols, %s new activities, %s new snapshots",
        counts["assets"],
        counts["activities_inserted"],
        counts["snapshots_inserted"],
    )


if __name__ == "__main__":
    print(f"Folioview listening on {config.HOST}:{config.PORT}", flush=True)
    try:
        app.run(
            host=config.HOST,
            port=config.PORT,
            single_process=True,
            auto_reload=False,
            access_log=False,
        )
    except OSError as error:
        print(f"Folioview failed to start: {error}", file=sys.stderr)
        raise
