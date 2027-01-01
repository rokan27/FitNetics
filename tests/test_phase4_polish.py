"""Phase 4 Feature Polish: Guest Data Carryover & Indian Portion Defaults."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import db
import app as fitnetics_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "phase4_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.delenv("AURAFIT_ADMIN_EMAIL", raising=False)
    fitnetics_app._AUTH_RATE_BUCKETS.clear()
    db.init_db()
    fitnetics_app.app.config["TESTING"] = True
    with fitnetics_app.app.test_client() as c:
        yield c


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}", "X-Client-Date": "2027-01-01"}


def test_guest_upgrade_carries_over_all_user_data(client):
    g_res = client.post("/api/auth/guest")
    assert g_res.status_code == 201
    gtok = g_res.get_json()["token"]
    gid = g_res.get_json()["user"]["id"]

    # Log food, water/weight, workout, measurement, and recipe as guest
    assert client.post(
        "/api/food-logs",
        json={"food_name": "Dal Tadka", "meal_type": "lunch", "serving": "1 katori", "calories": 195, "protein_g": 9, "carbs_g": 26, "fat_g": 6},
        headers=_hdr(gtok),
    ).status_code == 201
    assert client.put(
        "/api/metrics",
        json={"log_date": "2027-01-01", "water_ml": 750, "weight_kg": 71.5},
        headers=_hdr(gtok),
    ).status_code == 200
    assert client.post(
        "/api/workouts",
        json={"exercise_name": "Push-ups", "sets": 3, "reps": 15, "weight_kg": 0, "log_date": "2027-01-01"},
        headers=_hdr(gtok),
    ).status_code == 201
    assert client.put(
        "/api/measurements",
        json={"log_date": "2027-01-01", "waist_cm": 82.0},
        headers=_hdr(gtok),
    ).status_code == 200
    assert client.post(
        "/api/recipes",
        json={"recipe_name": "Oats Bowl", "servings": 1, "ingredients": [{"name": "Oats", "amount": 50, "unit": "g", "base_grams": 100, "calories": 389, "protein_g": 16.9, "carbs_g": 66.3, "fat_g": 6.9}]},
        headers=_hdr(gtok),
    ).status_code == 201

    # Upgrade guest -> permanent account
    up = client.post(
        "/api/auth/upgrade-guest",
        json={"name": "Gopal Real", "email": "gopal.real@example.com", "password": "MyPassword123!"},
        headers=_hdr(gtok),
    )
    assert up.status_code == 200
    assert up.get_json()["user"]["id"] == gid
    assert up.get_json()["user"]["is_guest"] is False

    # Every single record must still be intact
    dash = client.get("/api/dashboard?date=2027-01-01", headers=_hdr(gtok)).get_json()
    assert len(dash["foods"]) == 1 and dash["foods"][0]["food_name"] == "Dal Tadka"
    assert dash["metrics"]["water_ml"] == 750
    assert dash["metrics"]["weight_kg"] == 71.5
    assert len(client.get("/api/workouts?date=2027-01-01", headers=_hdr(gtok)).get_json()["history"]) == 1
    assert len(client.get("/api/measurements", headers=_hdr(gtok)).get_json()["measurements"]) == 1
    assert len(client.get("/api/recipes", headers=_hdr(gtok)).get_json()["recipes"]) == 1


def test_indian_portions_consistent_across_backend_web_and_shim():
    assert fitnetics_app.UNIT_WEIGHT_GRAMS["katori"] == 150.0
    assert fitnetics_app.UNIT_WEIGHT_GRAMS["roti"] == 35.0
    assert fitnetics_app.UNIT_WEIGHT_GRAMS["glass"] == 250.0

    app_js = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    shim_js = (ROOT / "mobile" / "android" / "app" / "src" / "main" / "assets" / "local-api-shim.js").read_text(encoding="utf-8")
    assert "roti: 35" in app_js
    assert "roti: 35" in shim_js
    assert "detectDefaultPortion(" in app_js
