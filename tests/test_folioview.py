"""End-to-end tests for Folioview.

The suite boots the real Sanic app on a free port against a throwaway SQLite
file and drives it with an HTTP client: authentication, the activity ledger,
derived holdings, the price table and the JSON API contract.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("data") / "folioview.db"
    port = _free_port()
    env = {
        **os.environ,
        "PORT": str(port),
        "HOST": "127.0.0.1",
        "DATABASE_PATH": str(db_path),
    }
    process = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 45
    while time.time() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            raise RuntimeError(f"server exited early:\n{output}")
        try:
            response = httpx.get(f"{base}/health", timeout=1.0)
            if response.status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.25)
    else:
        process.kill()
        raise RuntimeError("server did not become ready")
    yield base
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()


def csrf_token(client: httpx.Client, path: str = "/login") -> str:
    client.get(path)
    return client.cookies.get("fv_csrf", "")


def login(client: httpx.Client, email: str = "cenius@cenius.ai", password: str = "cenius"):
    csrf_token(client)
    return client.post(
        "/login",
        data={"email": email, "password": password, "next": "/dashboard", "csrf_token": client.cookies.get("fv_csrf", "")},
        follow_redirects=False,
    )


@pytest.fixture()
def client(server):
    with httpx.Client(base_url=server, follow_redirects=False) as http:
        yield http


@pytest.fixture()
def authed(server):
    with httpx.Client(base_url=server, follow_redirects=False) as http:
        response = login(http)
        assert response.status_code == 302, response.text
        yield http


# --------------------------------------------------------------------- auth


def test_health_is_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_anonymous_visitor_is_sent_to_login(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert response.headers["location"].startswith("/login")

    root = client.get("/")
    assert root.status_code == 302
    assert "/login" in root.headers["location"]


def test_login_page_shows_demo_credentials(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "cenius@cenius.ai" in response.text
    assert "cenius" in response.text


def test_wrong_credentials_share_one_message(client):
    unknown = client.post("/login", data={"email": "nobody@example.com", "password": "wrongpass"})
    known = client.post("/login", data={"email": "cenius@cenius.ai", "password": "wrongpass"})
    assert unknown.status_code == 401
    assert known.status_code == 401
    assert "Email or password is incorrect." in unknown.text
    assert "Email or password is incorrect." in known.text


def test_demo_login_sets_session_and_logout_revokes_it(server):
    with httpx.Client(base_url=server, follow_redirects=False) as http:
        response = login(http)
        assert response.status_code == 302
        assert response.headers["location"] == "/dashboard"
        set_cookie = response.headers.get("set-cookie", "")
        assert "fv_session=" in set_cookie
        assert "HttpOnly" in set_cookie
        assert "SameSite=lax" in set_cookie.lower() or "samesite=lax" in set_cookie.lower()

        me = http.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["user"]["email"] == "cenius@cenius.ai"

        logout = http.post("/logout", data={"csrf_token": http.cookies.get("fv_csrf", "")})
        assert logout.status_code == 302
        assert http.get("/api/auth/me").status_code == 401


def test_failed_logins_are_throttled(client):
    statuses = [
        client.post("/login", data={"email": "rate-limit-probe@example.com", "password": "nope"}).status_code
        for _ in range(11)
    ]
    assert statuses[0] == 401
    assert statuses[-1] == 429


def test_register_creates_two_default_accounts(server):
    with httpx.Client(base_url=server, follow_redirects=False) as http:
        csrf = csrf_token(http, "/register")
        response = http.post(
            "/register",
            data={
                "display_name": "Rae Okafor",
                "email": "rae.okafor@example.com",
                "password": "longenough1",
                "confirm_password": "longenough1",
                "csrf_token": csrf,
            },
        )
        assert response.status_code == 302
        assert response.headers["location"].startswith("/dashboard")
        accounts = http.get("/api/accounts").json()["accounts"]
        assert len(accounts) == 2
        holdings = http.get("/api/holdings").json()
        assert holdings["holdings"] == []
        assert holdings["total_market_value_usd"] == 0


# ---------------------------------------------------------------- dashboard


def test_dashboard_renders_seeded_value(authed):
    response = authed.get("/dashboard")
    assert response.status_code == 200
    assert "Net portfolio value" in response.text
    assert "$" in response.text
    assert "performance-data" in response.text
    assert "allocation-data" in response.text


def test_dashboard_apis_are_guarded(client):
    for path in (
        "/api/dashboard/summary",
        "/api/dashboard/performance",
        "/api/dashboard/allocation",
        "/api/holdings",
        "/api/activities",
        "/api/assets",
        "/api/accounts",
    ):
        assert client.get(path).status_code == 401, path


def test_summary_and_performance_series(authed):
    summary = authed.get("/api/dashboard/summary").json()
    assert summary["net_value_usd"] > 0
    assert summary["invested_cost_usd"] > 0
    assert summary["holding_count"] > 0

    performance = authed.get("/api/dashboard/performance").json()
    assert performance["days"] == 90
    series = performance["series"]
    assert len(series) == 90
    assert [point["date"] for point in series] == sorted(point["date"] for point in series)
    assert series[-1]["value_usd"] > 0


def test_allocation_converts_through_fx_and_sums_to_total(authed):
    allocation = authed.get("/api/dashboard/allocation").json()
    summary = authed.get("/api/dashboard/summary").json()
    sector_total = sum(slice_["value_usd"] for slice_ in allocation["sector"]["slices"])
    currency_total = sum(slice_["value_usd"] for slice_ in allocation["currency"]["slices"])
    assert sector_total == pytest.approx(summary["net_value_usd"], rel=1e-6)
    assert currency_total == pytest.approx(summary["net_value_usd"], rel=1e-6)
    currencies = {slice_["label"] for slice_ in allocation["currency"]["slices"]}
    assert {"USD", "EUR", "GBP"} <= currencies


# ----------------------------------------------------------------- holdings


def test_holdings_grouped_by_class_and_account(authed):
    payload = authed.get("/api/holdings").json()
    assert payload["by_asset_class"]
    assert payload["by_account"]
    first = payload["holdings"][0]
    for field in ("quantity", "average_cost", "current_price", "market_value_usd", "gain_usd", "weight"):
        assert field in first
    total_weight = sum(row["weight"] for row in payload["holdings"])
    assert total_weight == pytest.approx(1.0, rel=1e-6)


def test_quantity_is_buys_minus_sells_and_dividends_are_neutral(authed):
    activities = authed.get("/api/activities").json()["activities"]
    holdings = authed.get("/api/holdings").json()["holdings"]
    for holding in holdings:
        buys = sum(
            a["quantity"] for a in activities
            if a["type"] == "BUY" and a["asset_id"] == holding["asset_id"]
            and a["account_id"] == holding["account_id"]
        )
        sells = sum(
            a["quantity"] for a in activities
            if a["type"] == "SELL" and a["asset_id"] == holding["asset_id"]
            and a["account_id"] == holding["account_id"]
        )
        assert holding["quantity"] == pytest.approx(buys - sells, abs=1e-6)


def test_holdings_page_and_detail_page_render(authed):
    page = authed.get("/holdings")
    assert page.status_code == 200
    assert "By asset class" in page.text
    payload = authed.get("/api/holdings").json()
    asset_id = payload["holdings"][0]["asset_id"]
    detail = authed.get(f"/holdings/{asset_id}")
    assert detail.status_code == 200
    assert "Positions by account" in detail.text


# --------------------------------------------------------------- activities


def _activity_payload(client: httpx.Client, **overrides):
    accounts = client.get("/api/accounts").json()["accounts"]
    assets = client.get("/api/assets").json()["assets"]
    payload = {
        "type": "BUY",
        "trade_date": time.strftime("%Y-%m-%d"),
        "account_id": accounts[0]["id"],
        "asset_id": assets[0]["id"],
        "quantity": 5,
        "unit_price": 100.5,
        "fee": 1.25,
        "note": "API test buy",
    }
    payload.update(overrides)
    return payload


def test_create_buy_updates_holdings(authed):
    before = {
        (row["asset_id"], row["account_id"]): row["quantity"]
        for row in authed.get("/api/holdings").json()["holdings"]
    }
    payload = _activity_payload(authed, asset_id=1)
    response = authed.post(
        "/api/activities",
        json={**payload, "csrf_token": authed.cookies.get("fv_csrf", "")},
        headers={"x-csrf-token": authed.cookies.get("fv_csrf", "")},
    )
    assert response.status_code == 201, response.text
    created = response.json()["activity"]
    assert created["quantity"] == 5

    after = {
        (row["asset_id"], row["account_id"]): row["quantity"]
        for row in authed.get("/api/holdings").json()["holdings"]
    }
    key = (1, payload["account_id"])
    assert after[key] == pytest.approx(before.get(key, 0) + 5, abs=1e-6)

    ledger = authed.get("/api/activities").json()["activities"]
    assert ledger[0]["id"] == created["id"]


def test_dividend_keeps_quantity_and_shows_fee(authed):
    before = {
        (row["asset_id"], row["account_id"]): row["quantity"]
        for row in authed.get("/api/holdings").json()["holdings"]
    }
    payload = _activity_payload(authed, type="DIVIDEND", asset_id=1, quantity=10, unit_price=0.5, fee=0.75)
    response = authed.post(
        "/api/activities",
        json={**payload, "csrf_token": authed.cookies.get("fv_csrf", "")},
        headers={"x-csrf-token": authed.cookies.get("fv_csrf", "")},
    )
    assert response.status_code == 201, response.text
    created = response.json()["activity"]
    assert created["cash_impact"] == pytest.approx(10 * 0.5 - 0.75)
    after = {
        (row["asset_id"], row["account_id"]): row["quantity"]
        for row in authed.get("/api/holdings").json()["holdings"]
    }
    assert after == pytest.approx(before)


def test_oversell_is_rejected_with_field_error(authed):
    accounts = authed.get("/api/accounts").json()["accounts"]
    payload = _activity_payload(
        authed, type="SELL", asset_id=1, account_id=accounts[0]["id"], quantity=100000
    )
    response = authed.post(
        "/api/activities",
        json={**payload, "csrf_token": authed.cookies.get("fv_csrf", "")},
        headers={"x-csrf-token": authed.cookies.get("fv_csrf", "")},
    )
    assert response.status_code == 400
    assert "quantity" in response.json()["errors"]


def test_invalid_fields_are_rejected(authed):
    headers = {"x-csrf-token": authed.cookies.get("fv_csrf", "")}
    bad_fee = authed.post(
        "/api/activities",
        json={**_activity_payload(authed, fee=-3), "csrf_token": headers["x-csrf-token"]},
        headers=headers,
    )
    assert bad_fee.status_code == 400
    assert "fee" in bad_fee.json()["errors"]

    bad_date = authed.post(
        "/api/activities",
        json={**_activity_payload(authed, trade_date="2999-01-01"), "csrf_token": headers["x-csrf-token"]},
        headers=headers,
    )
    assert bad_date.status_code == 400
    assert "trade_date" in bad_date.json()["errors"]

    bad_asset = authed.post(
        "/api/activities",
        json={**_activity_payload(authed, asset_id=999999), "csrf_token": headers["x-csrf-token"]},
        headers=headers,
    )
    assert bad_asset.status_code == 400
    assert "asset_id" in bad_asset.json()["errors"]


def test_update_and_delete_activity(authed):
    headers = {"x-csrf-token": authed.cookies.get("fv_csrf", "")}
    create = authed.post(
        "/api/activities",
        json={**_activity_payload(authed, note="to be edited"), "csrf_token": headers["x-csrf-token"]},
        headers=headers,
    )
    assert create.status_code == 201
    activity_id = create.json()["activity"]["id"]

    update = authed.put(
        f"/api/activities/{activity_id}",
        json={
            **_activity_payload(authed, note="edited note", fee=9.5, trade_date="2024-02-02"),
            "csrf_token": headers["x-csrf-token"],
        },
        headers=headers,
    )
    assert update.status_code == 200, update.text
    assert update.json()["activity"]["fee"] == pytest.approx(9.5)
    assert update.json()["activity"]["trade_date"] == "2024-02-02"

    ledger = authed.get("/api/activities").json()["activities"]
    assert any(row["id"] == activity_id and row["note"] == "edited note" for row in ledger)

    delete = authed.delete(
        f"/api/activities/{activity_id}",
        headers={**headers, "csrf_token": headers["x-csrf-token"]},
    )
    assert delete.status_code == 200
    ledger = authed.get("/api/activities").json()["activities"]
    assert all(row["id"] != activity_id for row in ledger)


def test_activity_form_page_creates_row_and_reloads_persist(authed):
    page = authed.get("/activities/new")
    assert page.status_code == 200
    token = authed.cookies.get("fv_csrf", "")
    accounts = authed.get("/api/accounts").json()["accounts"]
    assets = authed.get("/api/assets").json()["assets"]
    form = {
        "csrf_token": token,
        "type": "BUY",
        "trade_date": time.strftime("%Y-%m-%d"),
        "account_id": accounts[0]["id"],
        "asset_id": assets[0]["id"],
        "quantity": "7",
        "unit_price": "45.5",
        "fee": "0.5",
        "note": "Form-driven buy",
    }
    response = authed.post("/activities/new", data=form)
    assert response.status_code == 302, response.text
    assert response.headers["location"].startswith("/activities")
    listing = authed.get("/activities")
    assert "Form-driven buy" in listing.text


def test_invalid_form_submission_keeps_values_and_shows_errors(authed):
    token = authed.cookies.get("fv_csrf", "")
    accounts = authed.get("/api/accounts").json()["accounts"]
    assets = authed.get("/api/assets").json()["assets"]
    response = authed.post(
        "/activities/new",
        data={
            "csrf_token": token,
            "type": "BUY",
            "trade_date": time.strftime("%Y-%m-%d"),
            "account_id": accounts[0]["id"],
            "asset_id": assets[0]["id"],
            "quantity": "-4",
            "unit_price": "45.5",
            "fee": "nope",
            "note": "kept note",
        },
    )
    assert response.status_code == 400
    assert "Quantity must be greater than zero." in response.text
    assert "Fee must be a number." in response.text
    assert "kept note" in response.text


def test_mutations_require_csrf(authed):
    response = authed.post("/api/activities", json=_activity_payload(authed))
    assert response.status_code == 403


# ------------------------------------------------------------------ prices


def test_price_update_revalues_dashboard(authed):
    token = authed.cookies.get("fv_csrf", "")
    headers = {"x-csrf-token": token}
    before = authed.get("/api/dashboard/summary").json()["net_value_usd"]
    response = authed.put(
        "/api/assets/1/price",
        json={"price": 500.0, "fx_to_usd": 1.0, "csrf_token": token},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["asset"]["current_price"] == pytest.approx(500.0)
    after = authed.get("/api/dashboard/summary").json()["net_value_usd"]
    assert after > before


def test_price_validation_rejects_negative(authed):
    token = authed.cookies.get("fv_csrf", "")
    response = authed.put(
        "/api/assets/1/price",
        json={"price": -5, "fx_to_usd": 1.0, "csrf_token": token},
        headers={"x-csrf-token": token},
    )
    assert response.status_code == 400
    assert "price" in response.json()["errors"]
    assets = {row["id"]: row for row in authed.get("/api/assets").json()["assets"]}
    assert assets[1]["current_price"] > 0


def test_price_page_form_saves(authed):
    token = authed.cookies.get("fv_csrf", "")
    response = authed.post(
        "/prices/2", data={"csrf_token": token, "price": "410.25", "fx_to_usd": "1"}
    )
    assert response.status_code == 302
    assert response.headers["location"].startswith("/prices")
    assets = {row["id"]: row for row in authed.get("/api/assets").json()["assets"]}
    assert assets[2]["current_price"] == pytest.approx(410.25)


def test_pages_require_login(client):
    for path in ("/holdings", "/activities", "/prices", "/activities/new"):
        response = client.get(path)
        assert response.status_code == 302, path
        assert response.headers["location"].startswith("/login")


# ------------------------------------------------------- ownership / IDOR


def test_activities_are_scoped_to_the_signed_in_user(server):
    with httpx.Client(base_url=server, follow_redirects=False) as other:
        csrf = csrf_token(other, "/register")
        other.post(
            "/register",
            data={
                "display_name": "Second Saver",
                "email": "second.saver@example.com",
                "password": "longenough1",
                "confirm_password": "longenough1",
                "csrf_token": csrf,
            },
        )
        mine = other.get("/api/activities").json()["activities"]
        assert mine == []

    with httpx.Client(base_url=server, follow_redirects=False) as demo:
        login(demo)
        demo_activities = demo.get("/api/activities").json()["activities"]
        target = demo_activities[0]["id"]

    with httpx.Client(base_url=server, follow_redirects=False) as other:
        login(other, "second.saver@example.com", "longenough1")
        token = other.cookies.get("fv_csrf", "")
        headers = {"x-csrf-token": token}
        # a foreign activity is invisible: same 404 as one that never existed
        probe = other.put(
            f"/api/activities/{target}",
            json={"quantity": 1, "csrf_token": token},
            headers=headers,
        )
        assert probe.status_code == 404
        delete = other.delete(f"/api/activities/{target}", headers={**headers, "csrf_token": token})
        assert delete.status_code == 404
        assert other.get("/api/activities").json()["activities"] == []
