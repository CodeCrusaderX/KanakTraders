"""End-to-end tests for Kanak Traders Phase 1 (Items, Parties, Sales, PDFs)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Use an isolated test SQLite database
TEST_DB = Path(__file__).resolve().parent / "test_kanak.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["KANAK_DB_URL"] = f"sqlite:///{TEST_DB}"

from app.db import REPORTS_DIR, init_tables  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_tables()
    with TestClient(app) as c:
        yield c
    if TEST_DB.exists():
        TEST_DB.unlink()


def test_health_and_ui(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    ui = client.get("/")
    assert ui.status_code == 200
    assert "KANAK TRADERS" in ui.text


def test_item_master_crud(client: TestClient):
    # Create
    r = client.post(
        "/api/items",
        json={
            "item_code": "ITM-0001",
            "item_name": "Wheat Flour 50kg",
            "unit": "BAG",
            "sale_rate": 1650.00,
            "purchase_rate": 1500.00,
            "opening_stock": 25.0,
        },
    )
    assert r.status_code == 201
    item = r.json()
    item_id = item["id"]

    # Search
    r = client.get("/api/items?q=Wheat")
    assert r.status_code == 200
    assert len(r.json()) == 1

    # Update
    r = client.put(
        f"/api/items/{item_id}",
        json={
            "item_code": "ITM-0001",
            "item_name": "Wheat Flour 50kg",
            "unit": "BAG",
            "sale_rate": 1700.00,
            "purchase_rate": 1520.00,
            "opening_stock": 30.0,
        },
    )
    assert r.status_code == 200
    assert float(r.json()["sale_rate"]) == 1700.00


def test_party_master_crud(client: TestClient):
    r = client.post(
        "/api/parties",
        json={
            "party_code": "PTY-0001",
            "party_name": "Sharma Kirana Store",
            "address": "Main Market",
            "city_state": "Jaipur, RJ",
            "mobile": "9876543210",
            "gstin": "08ABCDE1234F1Z5",
            "opening_balance": 5000.00,
            "party_type": "Customer",
        },
    )
    assert r.status_code == 201
    assert r.json()["party_name"] == "Sharma Kirana Store"

    r = client.get("/api/parties?q=Sharma")
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_sale_crud_and_pdfs(client: TestClient):
    items = client.get("/api/items").json()
    parties = client.get("/api/parties").json()
    item = items[0]
    party = parties[0]

    r = client.post(
        "/api/sales",
        json={
            "bill_no": "KT-0001",
            "bill_date": "2026-12-02",
            "party_id": party["id"],
            "party_name": party["party_name"],
            "party_address": party["address"],
            "party_mobile": party["mobile"],
            "party_gstin": party["gstin"],
            "payment_mode": "Cash",
            "remarks": "Urgent delivery",
            "discount_amount": 100.00,
            "other_charges": 50.00,
            "items": [
                {
                    "s_no": 1,
                    "item_id": item["id"],
                    "item_name": item["item_name"],
                    "unit": item["unit"],
                    "qty": 2.0,
                    "rate": 1700.00,
                }
            ],
        },
    )
    assert r.status_code == 201
    sale = r.json()
    assert float(sale["sub_total"]) == 3400.00
    assert float(sale["net_total"]) == 3350.00

    # Delivery Challan PDF (no rates)
    r_dc = client.get(f"/api/sales/{sale['id']}/pdf/delivery_challan")
    assert r_dc.status_code == 200
    assert r_dc.headers["content-type"] == "application/pdf"
    assert (REPORTS_DIR / "Delivery_Challan_KT-0001.pdf").exists()

    # Challan Rate PDF (with rates & totals)
    r_cr = client.get(f"/api/sales/{sale['id']}/pdf/challan_rate")
    assert r_cr.status_code == 200
    assert r_cr.headers["content-type"] == "application/pdf"
    assert (REPORTS_DIR / "Challan_Rate_KT-0001.pdf").exists()
