"""Phase 1 Security, Date Handling & Ownership Verification Suite."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import db
import app as fitnetics_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Create an isolated SQLite database and Flask test client per test."""
    test_db = tmp_path / "phase1_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.delenv("AURAFIT_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASS", raising=False)
    fitnetics_app._AUTH_RATE_BUCKETS.clear()
    db.init_db()
    fitnetics_app.app.config["TESTING"] = True
    with fitnetics_app.app.test_client() as c:
        yield c


def _register(client, name: str, email: str, password: str = "StrongPass123!"):
    return client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )


def _auth_hdr(token: str, client_date: str | None = None) -> dict[str, str]:
    hdr = {"Authorization": f"Bearer {token}"}
    if client_date:
        hdr["X-Client-Date"] = client_date
    return hdr


# -------------------------
# 1. Production Secret Enforcement
# -------------------------


def test_production_secret_fails_if_default_or_missing(monkeypatch):
    monkeypatch.setenv("AURAFIT_ENV", "production")
    monkeypatch.delenv("AURAFIT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="AURAFIT_SECRET"):
        fitnetics_app.configure_app_secret(fitnetics_app.app)

    monkeypatch.setenv("AURAFIT_SECRET", "change-this-secret-in-production")
    with pytest.raises(RuntimeError, match="AURAFIT_SECRET"):
        fitnetics_app.configure_app_secret(fitnetics_app.app)

    monkeypatch.setenv("AURAFIT_SECRET", "short")
    with pytest.raises(RuntimeError, match="AURAFIT_SECRET"):
        fitnetics_app.configure_app_secret(fitnetics_app.app)

    strong = "super-strong-prod-secret-987654321"
    monkeypatch.setenv("AURAFIT_SECRET", strong)
    assert fitnetics_app.configure_app_secret(fitnetics_app.app) == strong
    assert fitnetics_app.app.config["SECRET_KEY"] == strong


# -------------------------
# 2. Admin Bootstrap Controls
# -------------------------


def test_first_user_not_promoted_without_admin_email(client):
    r1 = _register(client, "Stranger One", "stranger1@example.com")
    assert r1.status_code == 201
    d1 = r1.get_json()
    assert d1["user"]["is_admin"] is False
    assert d1["user"]["role"] == "user"

    # Cannot hit admin overview
    adm = client.get("/api/admin/overview", headers=_auth_hdr(d1["token"]))
    assert adm.status_code == 403

    # Guest upgrade also stays regular user
    rg = client.post("/api/auth/guest")
    assert rg.status_code == 201
    gtok = rg.get_json()["token"]
    up = client.post(
        "/api/auth/upgrade-guest",
        json={"name": "Upgraded", "email": "upgraded@example.com", "password": "Password123!"},
        headers=_auth_hdr(gtok),
    )
    assert up.status_code == 200
    assert up.get_json()["user"]["is_admin"] is False
    assert up.get_json()["user"]["role"] == "user"


def test_only_configured_admin_email_becomes_super_admin(client, monkeypatch):
    monkeypatch.setenv("AURAFIT_ADMIN_EMAIL", "boss@fitnetics.test")
    r_user = _register(client, "Regular", "regular@fitnetics.test")
    assert r_user.status_code == 201
    assert r_user.get_json()["user"]["role"] == "user"

    r_boss = _register(client, "Boss", "boss@fitnetics.test")
    assert r_boss.status_code == 201
    assert r_boss.get_json()["user"]["role"] == "super_admin"
    assert r_boss.get_json()["user"]["is_admin"] is True


# -------------------------
# 3. Password Reset & Email Verification (Zero Token Leak)
# -------------------------


def test_reset_and_verify_unavailable_without_smtp(client):
    reg = _register(client, "Alice", "alice@example.com")
    tok = reg.get_json()["token"]

    r_existing = client.post("/api/auth/request-reset", json={"email": "alice@example.com"})
    r_missing = client.post("/api/auth/request-reset", json={"email": "nobody@example.com"})
    assert r_existing.status_code == 503
    assert r_missing.status_code == 503
    assert r_existing.get_json() == r_missing.get_json()
    assert "reset_token" not in r_existing.get_json()

    v_req = client.post("/api/auth/verify-email/request", headers=_auth_hdr(tok))
    assert v_req.status_code == 503
    assert "verification_token" not in v_req.get_json()


def test_reset_identical_response_and_smtp_flow(client, monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_FROM", "noreply@fitnetics.test")

    reg = _register(client, "Bob", "bob@example.com", "OldPass123!")
    session_tok = reg.get_json()["token"]

    sent_messages = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, u, p):
            pass

        def send_message(self, msg):
            sent_messages.append(msg)

    with patch("smtplib.SMTP", FakeSMTP):
        r_exist = client.post("/api/auth/request-reset", json={"email": "bob@example.com"})
        r_nonexist = client.post("/api/auth/request-reset", json={"email": "ghost@example.com"})

    assert r_exist.status_code == 200
    assert r_nonexist.status_code == 200
    assert r_exist.get_json() == r_nonexist.get_json()
    assert "reset_token" not in r_exist.get_json()
    assert len(sent_messages) == 1
    assert sent_messages[0]["To"] == "bob@example.com"

    # Extract reset token delivered ONLY to email and confirm reset works
    body_lines = [ln.strip() for ln in sent_messages[0].get_content().splitlines() if ln.strip()]
    emailed_token = next(ln for ln in body_lines if len(ln) >= 24 and " " not in ln)

    conf = client.post(
        "/api/auth/confirm-reset",
        json={"token": emailed_token, "new_password": "NewBrandPass456!"},
    )
    assert conf.status_code == 200

    # Prior session must be revoked & new password must log in
    assert client.get("/api/auth/me", headers=_auth_hdr(session_tok)).status_code == 401
    assert client.post("/api/auth/login", json={"email": "bob@example.com", "password": "OldPass123!"}).status_code == 401
    r_new = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "NewBrandPass456!"})
    assert r_new.status_code == 200
    new_tok = r_new.get_json()["token"]

    # Email verification also sends ONLY to email and never returns verification_token in HTTP JSON
    sent_messages.clear()
    with patch("smtplib.SMTP", FakeSMTP):
        v_req = client.post("/api/auth/verify-email/request", headers=_auth_hdr(new_tok))
    assert v_req.status_code == 200
    assert "verification_token" not in v_req.get_json()
    assert len(sent_messages) == 1
    v_lines = [ln.strip() for ln in sent_messages[0].get_content().splitlines() if ln.strip()]
    v_code = next(ln for ln in v_lines if len(ln) >= 24 and " " not in ln)
    v_conf = client.post("/api/auth/verify-email/confirm", json={"token": v_code}, headers=_auth_hdr(new_tok))
    assert v_conf.status_code == 200
    assert v_conf.get_json()["email_verified"] is True


# -------------------------
# 4. Food Logging, Copy Yesterday & Record Ownership
# -------------------------


def test_food_logging_copy_yesterday_and_cross_user_isolation(client):
    u1 = _register(client, "User A", "a@example.com").get_json()["token"]
    u2 = _register(client, "User B", "b@example.com").get_json()["token"]

    # Log yesterday's breakfast as User A
    log_res = client.post(
        "/api/food-logs",
        json={
            "food_name": "Masala Poha",
            "meal_type": "breakfast",
            "log_date": "2027-01-01",
            "serving": "1 bowl (200g)",
            "calories": 260,
            "protein_g": 6.0,
            "carbs_g": 46.0,
            "fat_g": 5.5,
        },
        headers=_auth_hdr(u1, "2027-01-02"),
    )
    assert log_res.status_code == 201
    log_id = log_res.get_json()["food_log"]["id"]

    # User B cannot read/update/favorite/delete User A's food log
    assert client.patch(f"/api/food-logs/{log_id}", json={"scale": 2}, headers=_auth_hdr(u2)).status_code == 404
    assert client.post(f"/api/food-logs/{log_id}/favorite", headers=_auth_hdr(u2)).status_code == 404
    assert client.delete(f"/api/food-logs/{log_id}", headers=_auth_hdr(u2)).status_code == 404

    # Copy Yesterday honors client `log_date` (previously failed because backend read `date`)
    cp = client.post(
        "/api/food-logs/copy-yesterday",
        json={"log_date": "2027-01-02"},
        headers=_auth_hdr(u1, "2027-01-02"),
    )
    assert cp.status_code == 200
    assert cp.get_json()["copied"] == 1

    # Verify copied food lands on 2027-01-02
    dash = client.get("/api/dashboard?date=2027-01-02", headers=_auth_hdr(u1, "2027-01-02"))
    assert dash.status_code == 200
    assert len(dash.get_json()["foods"]) == 1
    assert dash.get_json()["foods"][0]["food_name"] == "Masala Poha"

    # Cross-user workout & recipe isolation
    w1 = client.post(
        "/api/workouts",
        json={"exercise_name": "Squat", "sets": 3, "reps": 8, "weight_kg": 80, "log_date": "2027-01-02"},
        headers=_auth_hdr(u1),
    )
    wid = w1.get_json()["workout"]["id"]
    assert client.delete(f"/api/workouts/{wid}", headers=_auth_hdr(u2)).status_code == 404

    rec1 = client.post(
        "/api/recipes",
        json={
            "recipe_name": "Paneer Wrap",
            "servings": 2,
            "ingredients": [{"name": "Paneer", "amount": 100, "unit": "g", "base_grams": 100, "calories": 265, "protein_g": 18, "carbs_g": 1.2, "fat_g": 20.8}],
        },
        headers=_auth_hdr(u1),
    )
    rid = rec1.get_json()["recipe"]["id"]
    assert client.delete(f"/api/recipes/{rid}", headers=_auth_hdr(u2)).status_code == 404
    assert client.post(f"/api/recipes/{rid}/duplicate", headers=_auth_hdr(u2)).status_code == 404
    assert client.post(f"/api/recipes/{rid}/log", json={"log_date": "2027-01-02"}, headers=_auth_hdr(u2)).status_code == 404


# -------------------------
# 5. Client Local Date Wins Over UTC / Server Date
# -------------------------


def test_client_local_date_wins_over_server_date(client):
    tok = _register(client, "IST User", "ist@example.com").get_json()["token"]
    local_ist_date = "2027-01-03"  # e.g. client is already past midnight while UTC server is 2027-01-02

    # Profile initial weight log respects X-Client-Date when log_date omitted
    prof_res = client.put(
        "/api/profile",
        json={"age": 24, "gender": "male", "height_cm": 175, "weight_kg": 74, "log_initial_weight": True},
        headers=_auth_hdr(tok, local_ist_date),
    )
    assert prof_res.status_code == 200

    # Dashboard without ?date= param uses X-Client-Date
    dash = client.get("/api/dashboard", headers=_auth_hdr(tok, local_ist_date))
    assert dash.status_code == 200
    djson = dash.get_json()
    assert djson["selected_date"] == local_ist_date
    assert djson["metrics"]["weight_kg"] == 74

    # Updating metrics weight on X-Client-Date syncs back to profile weight_kg
    met = client.put(
        "/api/metrics",
        json={"log_date": local_ist_date, "weight_kg": 73.4},
        headers=_auth_hdr(tok, local_ist_date),
    )
    assert met.status_code == 200
    prof_after = client.get("/api/profile", headers=_auth_hdr(tok, local_ist_date)).get_json()["profile"]
    assert prof_after["weight_kg"] == 73.4


def test_frontend_and_offline_shim_use_local_date_without_utc_slice():
    app_js = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    shim_js = (ROOT / "mobile" / "android" / "app" / "src" / "main" / "assets" / "local-api-shim.js").read_text(encoding="utf-8")
    assert "toISOString().slice(0, 10)" not in app_js
    assert "toISOString().slice(0, 10)" not in shim_js
    assert "localDateIso(" in app_js
    assert '"X-Client-Date": localDateIso()' in app_js
    assert "/api/food-logs/copy-yesterday" in shim_js
