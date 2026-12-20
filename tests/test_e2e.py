"""End-to-end tests for Kanak Traders Phase 1 (Items, Parties, Sales, PDFs)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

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
    with app.test_client() as c:
        yield c
    if TEST_DB.exists():
        TEST_DB.unlink()


def test_health_and_ui(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"

    # Unauthenticated API access should be rejected
    unauth = client.get("/api/items")
    assert unauth.status_code == 401

    # Wrong password rejected
    bad_login = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert good_login.status_code == 200
    assert good_login.get_json()["authenticated"] is True

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["username"] == "admin"

    ui = client.get("/")
    assert ui.status_code == 200
    assert "Kanak Traders" in ui.get_data(as_text=True)


def test_item_master_crud(client):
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
    item = r.get_json()
    item_id = item["id"]

    # Search
    r = client.get("/api/items?q=Wheat")
    assert r.status_code == 200
    assert len(r.get_json()) == 1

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
    assert float(r.get_json()["sale_rate"]) == 1700.00


def test_party_master_crud(client):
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
    assert r.get_json()["party_name"] == "Sharma Kirana Store"

    r = client.get("/api/parties?q=Sharma")
    assert r.status_code == 200
    assert len(r.get_json()) == 1


def test_sale_crud_and_pdfs(client):
    items = client.get("/api/items").get_json()
    parties = client.get("/api/parties").get_json()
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
    sale = r.get_json()
    assert float(sale["sub_total"]) == 3400.00
    assert float(sale["net_total"]) == 3350.00

    # Delivery Challan PDF (no rates)
    r_dc = client.get(f"/api/sales/{sale['id']}/pdf/delivery_challan")
    assert r_dc.status_code == 200
    assert r_dc.headers["content-type"] == "application/pdf"
    assert (REPORTS_DIR / "D_Challan_KT-0001.pdf").exists()

    # Challan Rate PDF (with rates & totals)
    r_cr = client.get(f"/api/sales/{sale['id']}/pdf/challan_rate")
    assert r_cr.status_code == 200
    assert r_cr.headers["content-type"] == "application/pdf"
    assert (REPORTS_DIR / "Rate_Bill_KT-0001.pdf").exists()


def test_phase2_alphabetical_lists_and_new_fields(client):
    # Create items out of alphabetical order
    r1 = client.post("/api/items", json={"item_name": "Zebra Bolt", "sale_rate": 10.0, "opening_stock": 5.0, "remark": "R1"})
    r2 = client.post("/api/items", json={"item_name": "Alpha Nut", "sale_rate": 20.0, "opening_stock": 15.0, "remark": "R2"})
    assert r1.status_code == 201 and r2.status_code == 201
    items = client.get("/api/items").get_json()
    names = [i["item_name"] for i in items]
    assert names.index("Alpha Nut") < names.index("Zebra Bolt")

    # Create parties out of alphabetical order
    p1 = client.post(
        "/api/parties",
        json={
            "party_name": "Zed Traders",
            "address": "Line 1",
            "address2": "Line 2",
            "city": "Jaipur",
            "state": "RJ",
            "mobile": "9999999999",
            "opening_balance": 100.0,
            "remark": "VIP",
        },
    )
    p2 = client.post("/api/parties", json={"party_name": "Acme Corp", "city": "Delhi", "state": "DL"})
    assert p1.status_code == 201 and p2.status_code == 201
    parties = client.get("/api/parties").get_json()
    pnames = [p["party_name"] for p in parties]
    assert pnames.index("Acme Corp") < pnames.index("Zed Traders")


def test_phase2_purchase_reports_receipt_payment_and_quarter_a4_pdfs(client):
    item = client.post("/api/items", json={"item_name": "Copper Wire", "sale_rate": 150.0, "opening_stock": 10.0}).get_json()
    party = client.post("/api/parties", json={"party_name": "Bharat Metals", "city": "Pune", "state": "MH"}).get_json()

    # Sale + Sale Report PDF
    sale = client.post(
        "/api/sales",
        json={
            "bill_no": "KT-9001",
            "bill_date": "2026-12-03",
            "party_id": party["id"],
            "party_name": party["party_name"],
            "adj_amount": -10.0,
            "items": [{"s_no": 1, "item_id": item["id"], "item_name": item["item_name"], "qty": 2, "rate": 150.0}],
        },
    )
    assert sale.status_code == 201
    sale_id = sale.get_json()["id"]
    assert float(sale.get_json()["net_total"]) == 290.0

    for mode in ("d_challan", "rate_bill"):
        pdf_res = client.get(f"/api/sales/{sale_id}/pdf/{mode}")
        assert pdf_res.status_code == 200
        assert b"KANAK TRADERS" not in pdf_res.data.upper()

    sr_pdf = client.get("/api/sales/report/pdf?date_from=2026-12-01&date_to=2026-12-31")
    assert sr_pdf.status_code == 200 and sr_pdf.headers["content-type"] == "application/pdf"

    # Purchase + Purchase Report PDF
    pur = client.post(
        "/api/purchases",
        json={
            "bill_no": "PUR-9001",
            "bill_date": "2026-12-03",
            "party_id": party["id"],
            "party_name": party["party_name"],
            "adj_amount": 5.0,
            "items": [{"s_no": 1, "item_id": item["id"], "item_name": item["item_name"], "qty": 3, "rate": 100.0}],
        },
    )
    assert pur.status_code == 201
    pur_id = pur.get_json()["id"]
    assert float(pur.get_json()["net_total"]) == 305.0
    assert client.get(f"/api/purchases/{pur_id}/pdf").status_code == 200
    assert client.get("/api/purchases/report/pdf").status_code == 200

    # Receipt Entry
    rec = client.post(
        "/api/receipts",
        json={
            "receipt_no": "REC-9001",
            "receipt_date": "2026-12-03",
            "party_id": party["id"],
            "party_name": party["party_name"],
            "amount": 500.0,
            "payment_mode": "UPI",
            "remark": "Advance",
        },
    )
    assert rec.status_code == 201
    assert client.get(f"/api/receipts/{rec.get_json()['id']}/pdf").status_code == 200

    # Payment Entry
    pay = client.post(
        "/api/payments",
        json={
            "payment_no": "PAY-9001",
            "payment_date": "2026-12-03",
            "party_id": party["id"],
            "party_name": party["party_name"],
            "amount": 250.0,
            "payment_mode": "Cash",
            "remark": "Settled",
        },
    )
    assert pay.status_code == 201
    assert client.get(f"/api/payments/{pay.get_json()['id']}/pdf").status_code == 200


def test_phase3_statements_balances_stock_and_logout(client):
    parties = client.get("/api/parties").get_json()
    assert len(parties) >= 1
    party_id = parties[0]["id"]

    items = client.get("/api/items").get_json()
    assert len(items) >= 1
    item_id = items[0]["id"]

    # Party Statement + PDF
    ps = client.get(f"/api/reports/party-statement?party_id={party_id}")
    assert ps.status_code == 200
    ps_data = ps.get_json()
    assert "opening_balance" in ps_data
    assert "closing_balance" in ps_data
    assert "rows" in ps_data

    ps_pdf = client.get(f"/api/reports/party-statement/pdf?party_id={party_id}")
    assert ps_pdf.status_code == 200
    ps_file = REPORTS_DIR / ps_pdf.get_json()["filename"]
    assert ps_file.exists()
    assert b"Kanak Traders" not in ps_file.read_bytes()

    # All Party Balance + PDF
    apb = client.get("/api/reports/party-balances")
    assert apb.status_code == 200
    assert "rows" in apb.get_json()

    apb_pdf = client.get("/api/reports/party-balances/pdf")
    assert apb_pdf.status_code == 200
    apb_file = REPORTS_DIR / apb_pdf.get_json()["filename"]
    assert apb_file.exists()

    # Item Statement + PDF
    ist = client.get(f"/api/reports/item-statement?item_id={item_id}")
    assert ist.status_code == 200
    ist_data = ist.get_json()
    assert "opening_stock" in ist_data
    assert "closing_stock" in ist_data
    assert "rows" in ist_data

    ist_pdf = client.get(f"/api/reports/item-statement/pdf?item_id={item_id}")
    assert ist_pdf.status_code == 200
    ist_file = REPORTS_DIR / ist_pdf.get_json()["filename"]
    assert ist_file.exists()

    # All Item Stock + PDF
    ais = client.get("/api/reports/item-stock")
    assert ais.status_code == 200
    assert len(ais.get_json()["rows"]) >= 1

    ais_pdf = client.get("/api/reports/item-stock/pdf")
    assert ais_pdf.status_code == 200
    ais_file = REPORTS_DIR / ais_pdf.get_json()["filename"]
    assert ais_file.exists()

    # Logout & verify protected route is blocked again
    lo = client.post("/api/auth/logout")
    assert lo.status_code == 200
    assert client.get("/api/items").status_code == 401



def test_phase4_uniqueness_strict_validation_and_remarks(client):
    assert client.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).status_code == 200
    # 1. Case-insensitive uniqueness on Item Master
    r1 = client.post("/api/items", json={"item_name": "Cement", "sale_rate": "400.00"})
    assert r1.status_code == 201
    r_dup = client.post("/api/items", json={"item_name": "CEMENT", "sale_rate": "410.00"})
    assert r_dup.status_code == 409
    assert "already exists" in r_dup.get_json()["detail"]

    r2 = client.post("/api/items", json={"item_name": "Sand", "sale_rate": "50.00"})
    assert r2.status_code == 201
    r_put_dup = client.put(f"/api/items/{r2.get_json()['id']}", json={"item_name": "cement", "sale_rate": "50.00"})
    assert r_put_dup.status_code == 409

    # 2. Case-insensitive uniqueness on Party Master
    p1 = client.post("/api/parties", json={"party_name": "Alpha Traders"})
    assert p1.status_code == 201
    p_dup = client.post("/api/parties", json={"party_name": "ALPHA TRADERS"})
    assert p_dup.status_code == 409
    assert "already exists" in p_dup.get_json()["detail"]

    p2 = client.post("/api/parties", json={"party_name": "Beta Traders"})
    assert p2.status_code == 201
    p_put_dup = client.put(f"/api/parties/{p2.get_json()['id']}", json={"party_name": "alpha traders"})
    assert p_put_dup.status_code == 409

    item_id = r1.get_json()["id"]
    party_id = p1.get_json()["id"]

    # 3. Strict Sale & Purchase validation
    bad_party_sale = client.post(
        "/api/sales",
        json={
            "bill_date": "2026-04-01",
            "party_id": 999999,
            "party_name": "al",
            "items": [{"s_no": 1, "item_id": item_id, "item_name": "Cement", "qty": "1", "rate": "400"}],
        },
    )
    assert bad_party_sale.status_code == 400
    assert "No party found like 'al'" in bad_party_sale.get_json()["detail"]

    bad_item_pur = client.post(
        "/api/purchases",
        json={
            "bill_date": "2026-04-01",
            "party_id": party_id,
            "party_name": "Alpha Traders",
            "items": [{"s_no": 1, "item_id": 999999, "item_name": "ce", "qty": "1", "rate": "400"}],
        },
    )
    assert bad_item_pur.status_code == 400
    assert "No item found like 'ce'" in bad_item_pur.get_json()["detail"]

    # 4. Remark in Sale, Purchase & Party Statement + PDF
    s_res = client.post(
        "/api/sales",
        json={
            "bill_date": "2026-04-01",
            "party_id": party_id,
            "party_name": "Alpha Traders",
            "remark": "Urgent site delivery",
            "items": [{"s_no": 1, "item_id": item_id, "item_name": "Cement", "qty": "2", "rate": "400"}],
        },
    )
    assert s_res.status_code == 201
    assert s_res.get_json()["remark"] == "Urgent site delivery"

    pur_res = client.post(
        "/api/purchases",
        json={
            "bill_date": "2026-04-02",
            "party_id": party_id,
            "party_name": "Alpha Traders",
            "remark": "Godown stock",
            "items": [{"s_no": 1, "item_id": item_id, "item_name": "Cement", "qty": "5", "rate": "350"}],
        },
    )
    assert pur_res.status_code == 201
    assert pur_res.get_json()["remark"] == "Godown stock"

    ps = client.get(f"/api/reports/party-statement?party_id={party_id}")
    assert ps.status_code == 200
    remarks = [row["remark"] for row in ps.get_json()["rows"]]
    assert "Urgent site delivery" in remarks
    assert "Godown stock" in remarks

    ps_pdf = client.get(f"/api/reports/party-statement/pdf?party_id={party_id}")
    assert ps_pdf.status_code == 200
    pdf_file = client.get(ps_pdf.get_json()["url"])
    assert pdf_file.status_code == 200
    assert pdf_file.data.startswith(b"%PDF")


def test_phase5_category_master_and_sale_old_balance(client):
    # UI contains new Phase 5 elements
    home = client.get("/")
    assert home.status_code == 200
    assert b'id="sale-old-balance"' in home.data
    assert b'id="sale-grand-total"' in home.data
    assert b'id="view-category"' in home.data
    assert b'id="item-category-input"' in home.data

    # Category CRUD & case-insensitive uniqueness
    c1 = client.post("/api/categories", json={"category_name": "Hardware", "remark": "Tools & fittings"})
    assert c1.status_code == 201
    cat_id = c1.get_json()["id"]

    c_dup = client.post("/api/categories", json={"category_name": "hardware", "remark": ""})
    assert c_dup.status_code == 409

    c_list = client.get("/api/categories")
    assert c_list.status_code == 200
    assert any(c["category_name"] == "Hardware" for c in c_list.get_json())

    c_upd = client.put(f"/api/categories/{cat_id}", json={"category_name": "Hardware & Tools", "remark": "Updated"})
    assert c_upd.status_code == 200
    assert c_upd.get_json()["category_name"] == "Hardware & Tools"

    # Link Item to Category
    item_res = client.post(
        "/api/items",
        json={"item_name": "Hammer", "category_id": cat_id, "sale_rate": "250.00", "opening_stock": "10.00"},
    )
    assert item_res.status_code == 201
    item_data = item_res.get_json()
    assert item_data["category_id"] == cat_id
    assert item_data["category_name"] == "Hardware & Tools"

    # Block deleting category referenced by item
    c_del_blocked = client.delete(f"/api/categories/{cat_id}")
    assert c_del_blocked.status_code == 409

    # Delete item then delete category
    assert client.delete(f"/api/items/{item_data['id']}").status_code in (200, 204)
    assert client.delete(f"/api/categories/{cat_id}").status_code == 200

    # Sale Old Balance endpoint (/api/parties/<id>/balance)
    party_res = client.post("/api/parties", json={"party_name": "Balance Party", "opening_debit": "500.00"})
    assert party_res.status_code == 201
    p_id = party_res.get_json()["id"]
    bal_res = client.get(f"/api/parties/{p_id}/balance")
    assert bal_res.status_code == 200
    assert float(bal_res.get_json()["balance"]) == 500.0


def test_phase6_all_item_stock_a4_pdf_and_change_password(client):
    # 1. All Item Stock A4 PDF
    stock_pdf = client.get("/api/reports/item-stock/pdf")
    assert stock_pdf.status_code == 200
    pdf_url = stock_pdf.get_json()["url"]
    pdf_bytes = client.get(pdf_url)
    assert pdf_bytes.status_code == 200
    assert pdf_bytes.data.startswith(b"%PDF-")

    # 2. Change Password validation & persistence
    bad_cur = client.post(
        "/api/auth/change-password",
        json={"current_password": "wrong", "new_password": "newpass123", "confirm_password": "newpass123"},
    )
    assert bad_cur.status_code == 400

    empty_new = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin123", "new_password": "", "confirm_password": ""},
    )
    assert empty_new.status_code == 400

    mismatch = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin123", "new_password": "newpass123", "confirm_password": "other"},
    )
    assert mismatch.status_code == 400

    ok_res = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin123", "new_password": "newpass123", "confirm_password": "newpass123"},
    )
    assert ok_res.status_code == 200
    assert ok_res.get_json()["ok"] is True

    # Logout and verify old password fails while new password succeeds
    assert client.post("/api/auth/logout").status_code == 200
    assert client.post("/api/auth/login", json={"password": "admin123"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "newpass123"}).status_code == 200

    # Restore original password
    restore = client.post(
        "/api/auth/change-password",
        json={"current_password": "newpass123", "new_password": "admin123", "confirm_password": "admin123"},
    )
    assert restore.status_code == 200



def test_sale_send_whatsapp_rate_bill(client, monkeypatch):
    # Create an item and two parties (one with mobile, one without)
    item_res = client.post(
        "/api/items",
        json={"item_name": "WA Test Item", "code": "WA01", "unit": "PCS", "sale_rate": 100.0, "purchase_rate": 80.0},
    )
    assert item_res.status_code in (200, 201), item_res.get_json()
    item = item_res.get_json()

    p1_res = client.post(
        "/api/parties",
        json={"party_name": "WA Party With Mobile", "mobile": "9876543210", "city": "Jaipur"},
    )
    assert p1_res.status_code in (200, 201), p1_res.get_json()
    party_with_mobile = p1_res.get_json()

    p2_res = client.post(
        "/api/parties",
        json={"party_name": "WA Party No Mobile", "mobile": "", "city": "Jaipur"},
    )
    assert p2_res.status_code in (200, 201), p2_res.get_json()
    party_no_mobile = p2_res.get_json()

    s1_res = client.post(
        "/api/sales",
        json={
            "bill_no": "WA-101",
            "bill_date": "2026-12-10",
            "party_id": party_with_mobile["id"],
            "party_name": party_with_mobile["party_name"],
            "party_mobile": "9876543210",
            "items": [{"s_no": 1, "item_id": item["id"], "item_name": item["item_name"], "qty": 2, "rate": 100.0}],
        },
    )
    assert s1_res.status_code in (200, 201), s1_res.get_json()
    sale_with_mobile = s1_res.get_json()

    s2_res = client.post(
        "/api/sales",
        json={
            "bill_no": "WA-102",
            "bill_date": "2026-12-10",
            "party_id": party_no_mobile["id"],
            "party_name": party_no_mobile["party_name"],
            "party_mobile": "",
            "items": [{"s_no": 1, "item_id": item["id"], "item_name": item["item_name"], "qty": 1, "rate": 100.0}],
        },
    )
    assert s2_res.status_code in (200, 201), s2_res.get_json()
    sale_no_mobile = s2_res.get_json()

    # 1. Missing mobile -> 400
    monkeypatch.setenv("WHATSAPP_TOKEN", "test-token")
    monkeypatch.setenv("WHATSAPP_PHONE_ID", "123456789")
    res_no_mobile = client.post(f"/api/sales/{sale_no_mobile['id']}/send-whatsapp")
    assert res_no_mobile.status_code == 400

    # 2. Missing config -> recorded as skipped in the outbox, billing unaffected
    monkeypatch.delenv("WHATSAPP_TOKEN", raising=False)
    monkeypatch.delenv("WHATSAPP_PHONE_ID", raising=False)
    res_no_cfg = client.post(f"/api/sales/{sale_with_mobile['id']}/send-whatsapp")
    assert res_no_cfg.status_code == 200
    assert res_no_cfg.get_json()["status"] == "skipped"

    # 3. Mocked Meta Media + Messages API success -> 200
    monkeypatch.setenv("WHATSAPP_TOKEN", "test-token")
    monkeypatch.setenv("WHATSAPP_PHONE_ID", "123456789")
    monkeypatch.setenv("WHATSAPP_COUNTRY_CODE", "91")
    monkeypatch.setenv("WHATSAPP_SEND_SYNC", "1")

    calls = []

    class DummyResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.ok = 200 <= status_code < 300
            self.text = str(payload)

        def json(self):
            return self._payload

    def fake_post(url, headers=None, data=None, files=None, json=None, timeout=None):
        calls.append({"url": url, "data": data, "json": json})
        if url.endswith("/media"):
            return DummyResp(200, {"id": "media-abc-123"})
        if url.endswith("/messages"):
            return DummyResp(200, {"messages": [{"id": "wamid.xyz.999"}]})
        return DummyResp(404, {"error": {"message": "Unknown URL"}})

    import requests

    monkeypatch.setattr(requests, "post", fake_post)

    res_ok = client.post(f"/api/sales/{sale_with_mobile['id']}/send-whatsapp")
    assert res_ok.status_code == 200
    body = res_ok.get_json()
    assert body["ok"] is True
    assert body["to"] == "919876543210"
    assert body["media_id"] == "media-abc-123"
    assert body["message_id"] == "wamid.xyz.999"
    assert len(calls) == 2
    assert calls[0]["url"] == "https://graph.facebook.com/v21.0/123456789/media"
    assert calls[1]["url"] == "https://graph.facebook.com/v21.0/123456789/messages"
    # Template message with the PDF as document header (works outside 24h window)
    template = calls[1]["json"]["template"]
    assert calls[1]["json"]["type"] == "template"
    assert template["name"] == "sale_bill"
    header = template["components"][0]["parameters"][0]
    assert header["document"]["id"] == "media-abc-123"
    body_params = [p["text"] for p in template["components"][1]["parameters"]]
    assert body_params[1] == "WA-101"

    # 4. Automatic send on bill creation + outbox + webhook delivery status
    calls.clear()
    auto_res = client.post(
        "/api/sales",
        json={
            "bill_no": "WA-103",
            "bill_date": "2026-12-10",
            "party_id": party_with_mobile["id"],
            "party_name": party_with_mobile["party_name"],
            "party_mobile": "9876543210",
            "items": [{"s_no": 1, "item_id": item["id"], "item_name": item["item_name"], "qty": 1, "rate": 100.0}],
        },
    )
    assert auto_res.status_code == 201
    assert auto_res.get_json()["whatsapp"]["status"] == "sent"
    assert len(calls) == 2  # media upload + template message, no button pressed

    outbox = client.get("/api/whatsapp/outbox?status=sent").get_json()
    assert any(r["doc_type"] == "sale" and r["message_id"] == "wamid.xyz.999" for r in outbox)

    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "verify-me")
    verify = client.get("/api/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=verify-me&hub.challenge=42")
    assert verify.status_code == 200 and verify.get_data(as_text=True) == "42"
    hook = client.post("/api/whatsapp/webhook", json={"entry": [{"changes": [{"value": {
        "statuses": [{"id": "wamid.xyz.999", "status": "delivered"}]}}]}]})
    assert hook.status_code == 200
    delivered = client.get("/api/whatsapp/outbox?status=delivered").get_json()
    assert any(r["message_id"] == "wamid.xyz.999" for r in delivered)


def test_import_mdb_developer_password_check(client):
    res = client.post(
        "/api/auth/import-mdb",
        data={"developer_password": "wrong-password"},
    )
    assert res.status_code == 403
    assert res.get_json()["detail"] == "Contact Raj Consultancy Services for accessing this feature"


def test_whatsapp_inbox_inbound_reply_and_opt_out(client, monkeypatch):
    client.post("/api/parties", json={"party_name": "Inbox Test Party", "mobile": "9812345678"})
    # Inbound customer reply arrives via webhook (twice: Meta retry must dedupe)
    payload = {"entry": [{"changes": [{"value": {
        "contacts": [{"wa_id": "919812345678", "profile": {"name": "Inbox Test Party"}}],
        "messages": [{"id": "wamid.in.1", "from": "919812345678", "type": "text",
                      "text": {"body": "Bill mil gaya, kal payment kar dunga"}}],
    }}]}]}
    assert client.post("/api/whatsapp/webhook", json=payload).status_code == 200
    assert client.post("/api/whatsapp/webhook", json=payload).status_code == 200

    conversations = client.get("/api/whatsapp/inbox").get_json()
    conv = next(c for c in conversations if c["mobile"] == "919812345678")
    assert conv["party_name"] == "Inbox Test Party"
    assert conv["unread"] == 1
    assert client.get("/api/whatsapp/inbox-unread-count").get_json()["unread"] >= 1

    thread = client.get("/api/whatsapp/inbox/919812345678").get_json()
    assert thread["window_open"] is True
    assert len([m for m in thread["messages"] if m["direction"] == "in"]) == 1

    # Reply from the software (mocked Meta send)
    import requests

    class DummyResp:
        status_code = 200
        ok = True
        text = "{}"
        def json(self):
            return {"messages": [{"id": "wamid.out.1"}]}

    monkeypatch.setenv("WHATSAPP_TOKEN", "test-token")
    monkeypatch.setenv("WHATSAPP_PHONE_ID", "123456789")
    monkeypatch.setattr(requests, "post", lambda *a, **k: DummyResp())
    reply = client.post("/api/whatsapp/inbox/919812345678/reply",
                        json={"text": "Dhanyavaad, koi dikkat ho to batayein"})
    assert reply.status_code == 200, reply.get_json()
    assert reply.get_json()["direction"] == "out"

    # STOP opts the party out of automatic WhatsApp documents
    stop = {"entry": [{"changes": [{"value": {"messages": [
        {"id": "wamid.in.2", "from": "919812345678", "type": "text",
         "text": {"body": "STOP"}}]}}]}]}
    assert client.post("/api/whatsapp/webhook", json=stop).status_code == 200
    parties = client.get("/api/parties").get_json()
    party = next(p for p in parties if p["party_name"] == "Inbox Test Party")
    assert party["whatsapp_opt_in"] is False
