"""Authentication pages and auth JSON API."""

from __future__ import annotations

from sanic import Blueprint, Request
from sanic.response import HTTPResponse, json as json_response, redirect

from .. import auth, config, throttle
from ..db import db
from ..web import api_error, render, safe_next

pages = Blueprint("auth_pages", url_prefix="/")
api = Blueprint("auth_api", url_prefix="/api/auth")

# A dummy hash so an unknown email costs the same scrypt work as a real one,
# which keeps the "one message, one timing" rule for bad credentials.
_DUMMY_HASH, _DUMMY_SALT = auth.hash_password("folioview-dummy-password")


def set_session_cookie(response: HTTPResponse, token: str) -> None:
    response.add_cookie(
        config.SESSION_COOKIE,
        token,
        httponly=True,
        samesite="Lax",
        secure=False,  # previews run over plain http; enable behind TLS at deploy
        path="/",
        max_age=config.SESSION_TTL_DAYS * 24 * 3600,
    )


def clear_session_cookie(response: HTTPResponse) -> None:
    response.delete_cookie(config.SESSION_COOKIE, path="/")


def _authenticate(email: str, password: str, user: dict | None) -> bool:
    if user is None:
        auth.verify_password(password, _DUMMY_HASH, _DUMMY_SALT)
        return False
    return auth.verify_password(password, user["password_hash"], user["password_salt"])


@pages.get("/login")
async def login_page(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None):
        return redirect("/dashboard", status=302)
    return render(
        request,
        "login.html",
        page_title="Sign in",
        form={"email": "", "next": safe_next(request.args.get("next"))},
        errors={},
        next_path=safe_next(request.args.get("next")),
    )


@pages.post("/login")
async def login_submit(request: Request) -> HTTPResponse:
    form = request.form
    email = (form.get("email") or "").strip()
    password = form.get("password") or ""
    next_path = safe_next(form.get("next"))

    errors: dict[str, str] = {}
    if not email:
        errors["email"] = "Enter your email address."
    elif not auth.validate_email(email):
        errors["email"] = "Enter a valid email address, like you@example.com."
    if not password:
        errors["password"] = "Enter your password."

    if errors:
        return render(
            request,
            "login.html",
            status=400,
            page_title="Sign in",
            form={"email": email, "next": next_path},
            errors=errors,
            next_path=next_path,
        )

    throttle_key = throttle.client_key(request)
    if throttle.is_blocked(throttle_key):
        response = render(
            request,
            "login.html",
            status=429,
            page_title="Sign in",
            form={"email": email, "next": next_path},
            errors={"form": "Too many failed attempts. Try again in a minute."},
            next_path=next_path,
        )
        response.headers["Retry-After"] = str(throttle.retry_after())
        return response

    async with db() as conn:
        user = await auth.find_user_by_email(conn, email)
        if not _authenticate(email, password, user):
            throttle.record_failure(throttle_key)
            return render(
                request,
                "login.html",
                status=401,
                page_title="Sign in",
                form={"email": email, "next": next_path},
                errors={"form": "Email or password is incorrect."},
                next_path=next_path,
            )
        token = await auth.start_session(conn, int(user["id"]))
        await conn.commit()
    throttle.clear(throttle_key)

    response = redirect(next_path, status=302)
    set_session_cookie(response, token)
    return response


@pages.get("/register")
async def register_page(request: Request) -> HTTPResponse:
    if getattr(request.ctx, "user", None):
        return redirect("/dashboard", status=302)
    return render(
        request,
        "register.html",
        page_title="Create account",
        form={"display_name": "", "email": ""},
        errors={},
    )


@pages.post("/register")
async def register_submit(request: Request) -> HTTPResponse:
    form = request.form
    display_name = (form.get("display_name") or "").strip()
    email = (form.get("email") or "").strip()
    password = form.get("password") or ""
    confirm = form.get("confirm_password") or ""

    errors: dict[str, str] = {}
    if len(display_name) < 2:
        errors["display_name"] = "Enter your name (at least 2 characters)."
    elif len(display_name) > 60:
        errors["display_name"] = "Name must be 60 characters or fewer."
    if not auth.validate_email(email):
        errors["email"] = "Enter a valid email address, like you@example.com."
    password_error = auth.validate_password(password)
    if password_error:
        errors["password"] = password_error
    if password != confirm:
        errors["confirm_password"] = "Passwords do not match."

    if not errors:
        async with db() as conn:
            existing = await auth.find_user_by_email(conn, email)
            if existing is not None:
                errors["email"] = "An account with this email already exists."
            else:
                user_id = await auth.create_user(
                    conn, email=email, display_name=display_name, password=password
                )
                await auth.create_default_accounts(conn, user_id)
                token = await auth.start_session(conn, user_id)
                await conn.commit()
                response = redirect("/dashboard?flash=welcome", status=302)
                set_session_cookie(response, token)
                return response

    return render(
        request,
        "register.html",
        status=400,
        page_title="Create account",
        form={"display_name": display_name, "email": email},
        errors=errors,
    )


@pages.post("/logout")
async def logout(request: Request) -> HTTPResponse:
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        async with db() as conn:
            await auth.revoke_session(conn, token)
    response = redirect("/login", status=302)
    clear_session_cookie(response)
    return response


@pages.post("/demo-login")
async def demo_login(request: Request) -> HTTPResponse:
    """One-click sign in for the seeded demo portfolio (credentials are public)."""
    async with db() as conn:
        user = await auth.find_user_by_email(conn, config.DEMO_EMAIL)
        if user is None:
            return render(
                request,
                "not_found.html",
                status=404,
                page_title="Demo login unavailable",
                message="The demo account has not been seeded yet.",
            )
        token = await auth.start_session(conn, int(user["id"]))
        await conn.commit()
    response = redirect("/dashboard", status=302)
    set_session_cookie(response, token)
    return response


@api.post("/register")
async def api_register(request: Request) -> HTTPResponse:
    payload = request.json if isinstance(request.json, dict) else {}
    display_name = str(payload.get("display_name") or "").strip()
    email = str(payload.get("email") or "").strip()
    password = str(payload.get("password") or "")
    errors: dict[str, str] = {}
    if len(display_name) < 2:
        errors["display_name"] = "Enter your name (at least 2 characters)."
    if not auth.validate_email(email):
        errors["email"] = "Enter a valid email address."
    password_error = auth.validate_password(password)
    if password_error:
        errors["password"] = password_error
    if errors:
        return api_error(errors)

    async with db() as conn:
        if await auth.find_user_by_email(conn, email) is not None:
            return api_error({"email": "An account with this email already exists."}, status=409)
        user_id = await auth.create_user(
            conn, email=email, display_name=display_name, password=password
        )
        await auth.create_default_accounts(conn, user_id)
        token = await auth.start_session(conn, user_id)
        await conn.commit()
    response = json_response(
        {"user": {"id": user_id, "email": email.lower(), "display_name": display_name}},
        status=201,
    )
    set_session_cookie(response, token)
    return response


@api.post("/login")
async def api_login(request: Request) -> HTTPResponse:
    payload = request.json if isinstance(request.json, dict) else {}
    email = str(payload.get("email") or "").strip()
    password = str(payload.get("password") or "")
    throttle_key = f"{(request.remote_addr or 'local')}:{email}".lower()
    if throttle.is_blocked(throttle_key):
        response = json_response({"error": "Too many failed attempts. Try again shortly."}, status=429)
        response.headers["Retry-After"] = str(throttle.retry_after())
        return response
    async with db() as conn:
        user = await auth.find_user_by_email(conn, email) if email else None
        if not _authenticate(email, password, user):
            throttle.record_failure(throttle_key)
            return json_response({"error": "Email or password is incorrect."}, status=401)
        token = await auth.start_session(conn, int(user["id"]))
        await conn.commit()
    throttle.clear(throttle_key)
    response = json_response(
        {
            "user": {
                "id": user["id"],
                "email": user["email"],
                "display_name": user["display_name"],
            }
        }
    )
    set_session_cookie(response, token)
    return response


@api.post("/logout")
async def api_logout(request: Request) -> HTTPResponse:
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        async with db() as conn:
            await auth.revoke_session(conn, token)
    response = json_response({"ok": True})
    clear_session_cookie(response)
    return response


@api.get("/me")
async def api_me(request: Request) -> HTTPResponse:
    user = getattr(request.ctx, "user", None)
    if user is None:
        return json_response({"error": "authentication required"}, status=401)
    return json_response({"user": user})


__all__ = ["pages", "api"]
