"""Microsoft Access (.mdb) data import service for Kanak Traders."""

from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Category,
    Item,
    Party,
    Payment,
    Purchase,
    PurchaseItem,
    Receipt,
    Sale,
    SaleItem,
)

PRIORITY_TABLES = [
    "HeadItemCategory",
    "HeadItem",
    "ClientMaster",
    "SaleMaster",
    "SaleDetails",
    "PurMaster",
    "PurDetails",
    "RecMaster",
    "PayMaster",
]


def _to_decimal(val: Any, default: str = "0.00") -> Decimal:
    if val is None or str(val).strip() == "":
        return Decimal(default)
    try:
        return Decimal(str(val).strip())
    except (InvalidOperation, ValueError):
        return Decimal(default)


def _parse_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val or "").strip()
    if not s:
        return date.today()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%m/%d/%y %H:%M:%S", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return date.today()


def _clean_str(val: Any, max_len: int = 255) -> str:
    s = str(val or "").strip()
    return s[:max_len]


def _read_mdb_tables(mdb_path: Path, table_names: list[str]) -> dict[str, list[dict[str, Any]]]:
    """Read specified tables from an .mdb file using mdb-export, pyodbc, or access_parser."""
    if not mdb_path.exists():
        raise FileNotFoundError(f"MDB file not found: {mdb_path}")

    # 1. Try mdb-export (mdbtools)
    if shutil.which("mdb-export"):
        result: dict[str, list[dict[str, Any]]] = {}
        avail_proc = subprocess.run(
            ["mdb-tables", "-1", str(mdb_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        avail_map = {t.strip().lower(): t.strip() for t in avail_proc.stdout.splitlines() if t.strip()}
        for t in table_names:
            actual = avail_map.get(t.lower())
            if not actual:
                result[t] = []
                continue
            proc = subprocess.run(
                ["mdb-export", str(mdb_path), actual],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                reader = csv.DictReader(io.StringIO(proc.stdout))
                result[t] = list(reader)
            else:
                result[t] = []
        return result

    # 2. Try pyodbc (Windows Access driver)
    try:
        import pyodbc  # type: ignore

        conn_str = (
            r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};"
            f"DBQ={mdb_path};"
        )
        with pyodbc.connect(conn_str) as conn:
            cursor = conn.cursor()
            avail_map = {
                row.table_name.lower(): row.table_name
                for row in cursor.tables(tableType="TABLE")
            }
            result = {}
            for t in table_names:
                actual = avail_map.get(t.lower())
                if not actual:
                    result[t] = []
                    continue
                cursor.execute(f"SELECT * FROM [{actual}]")
                cols = [col[0] for col in cursor.description]
                result[t] = [dict(zip(cols, r)) for r in cursor.fetchall()]
            return result
    except Exception:
        pass

    # 3. Pure-Python fallback via access_parser
    from access_parser import AccessParser  # type: ignore

    parsed = AccessParser(str(mdb_path))
    avail_map = {k.lower(): k for k in parsed.catalog.keys()}
    result = {}
    for t in table_names:
        actual = avail_map.get(t.lower())
        if not actual:
            result[t] = []
            continue
        tbl = parsed.parse_table(actual)
        cols = list(tbl.keys())
        nrows = len(tbl[cols[0]]) if cols else 0
        rows = [{c: tbl[c][i] for c in cols} for i in range(nrows)]
        result[t] = rows
    return result


def import_from_mdb(mdb_path: Path, db: Session) -> dict[str, int]:
    """Import all 9 priority tables from TallyAcc.mdb in dependency order inside a transaction."""
    tables = _read_mdb_tables(mdb_path, PRIORITY_TABLES)
    counts: dict[str, int] = {
        "categories": 0,
        "items": 0,
        "parties": 0,
        "sales": 0,
        "sale_items": 0,
        "purchases": 0,
        "purchase_items": 0,
        "receipts": 0,
        "payments": 0,
    }

    # Preload existing records to skip duplicates safely
    cat_by_name: dict[str, Category] = {
        c.category_name.strip().lower(): c
        for c in db.scalars(select(Category)).all()
    }
    item_by_name: dict[str, Item] = {
        i.item_name.strip().lower(): i
        for i in db.scalars(select(Item)).all()
    }
    existing_item_codes: set[str] = {
        c.upper() for c in db.scalars(select(Item.item_code)).all()
    }
    party_by_name: dict[str, Party] = {
        p.party_name.strip().lower(): p
        for p in db.scalars(select(Party)).all()
    }
    party_by_norm: dict[str, Party] = {
        re.sub(r"[\s.]+", "", p.party_name.lower()): p
        for p in party_by_name.values()
    }

    def _find_party(raw_name: str) -> Party | None:
        key = raw_name.strip().lower()
        return party_by_name.get(key) or party_by_norm.get(re.sub(r"[\s.]+", "", key))
    existing_party_codes: set[str] = {
        c.upper() for c in db.scalars(select(Party.party_code)).all()
    }
    existing_sale_nos: set[str] = set(db.scalars(select(Sale.bill_no)).all())
    existing_pur_nos: set[str] = set(db.scalars(select(Purchase.bill_no)).all())
    existing_rec_nos: set[str] = set(db.scalars(select(Receipt.receipt_no)).all())
    existing_pay_nos: set[str] = set(db.scalars(select(Payment.payment_no)).all())

    # 1. HeadItemCategory -> Category
    for row in tables.get("HeadItemCategory", []):
        name = _clean_str(row.get("Category"), 120)
        if not name or name.lower() in cat_by_name:
            continue
        cat = Category(category_name=name, remark="")
        db.add(cat)
        db.flush()
        cat_by_name[name.lower()] = cat
        counts["categories"] += 1

    # 2. HeadItem -> Item
    item_idx = len(existing_item_codes) + 1
    for row in tables.get("HeadItem", []):
        name = _clean_str(row.get("Item"), 150)
        if not name or name.lower() in item_by_name:
            continue
        cat_name = _clean_str(row.get("Category"), 120)
        cat_obj = cat_by_name.get(cat_name.lower()) if cat_name else None
        if cat_name and cat_obj is None:
            cat_obj = Category(category_name=cat_name, remark="")
            db.add(cat_obj)
            db.flush()
            cat_by_name[cat_name.lower()] = cat_obj
            counts["categories"] += 1

        unit = _clean_str(row.get("Unit"), 32)
        if unit in ("", "0", "00"):
            unit = "PCS"
        remark = _clean_str(row.get("Remark"), 255)
        if remark in ("0", "00"):
            remark = ""

        while f"ITM-{item_idx:04d}" in existing_item_codes:
            item_idx += 1
        code = f"ITM-{item_idx:04d}"
        existing_item_codes.add(code)
        item_idx += 1

        item = Item(
            item_code=code,
            item_name=name,
            category_id=cat_obj.id if cat_obj else None,
            unit=unit,
            sale_rate=_to_decimal(row.get("SaleRate"), "0.00"),
            purchase_rate=_to_decimal(row.get("PurRate"), "0.00"),
            opening_stock=_to_decimal(row.get("OpSt"), "0.000"),
            remark=remark,
        )
        db.add(item)
        db.flush()
        item_by_name[name.lower()] = item
        counts["items"] += 1

    # 3. ClientMaster -> Party
    party_idx = len(existing_party_codes) + 1
    for row in tables.get("ClientMaster", []):
        name = _clean_str(row.get("Name"), 150)
        if not name or name.lower() in party_by_name:
            continue

        while f"PTY-{party_idx:04d}" in existing_party_codes:
            party_idx += 1
        code = f"PTY-{party_idx:04d}"
        existing_party_codes.add(code)
        party_idx += 1

        op_dr = _to_decimal(row.get("OpDr"), "0.00")
        op_cr = _to_decimal(row.get("OpCr"), "0.00")
        city = _clean_str(row.get("Area"), 120)
        ctype = _clean_str(row.get("ClientType"), 32)
        party_type = "Supplier" if "pur" in ctype.lower() or "sup" in ctype.lower() else "Customer"

        party = Party(
            party_code=code,
            party_name=name,
            address=_clean_str(row.get("Address"), 255),
            city=city,
            city_state=city,
            mobile=_clean_str(row.get("Phone"), 20),
            gstin=_clean_str(row.get("TINNo") or row.get("StNo"), 20),
            opening_debit=op_dr,
            opening_credit=op_cr,
            opening_balance=op_dr - op_cr,
            party_type=party_type,
        )
        db.add(party)
        db.flush()
        party_by_name[name.lower()] = party
        party_by_norm[re.sub(r"[\s.]+", "", name.lower())] = party
        counts["parties"] += 1

    # Group SaleDetails by SaleNo
    sale_details_map: dict[str, list[dict[str, Any]]] = {}
    for d in tables.get("SaleDetails", []):
        sno = _clean_str(d.get("SaleNo"), 32)
        if sno:
            sale_details_map.setdefault(sno, []).append(d)

    # 4. SaleMaster + SaleDetails -> Sale + SaleItem
    for row in tables.get("SaleMaster", []):
        bill_no = _clean_str(row.get("SaleNo"), 32)
        if not bill_no or bill_no in existing_sale_nos:
            continue
        party_name = _clean_str(row.get("SaleParty"), 150)
        party = _find_party(party_name)
        if party is None:
            continue

        sale = Sale(
            bill_no=bill_no,
            bill_date=_parse_date(row.get("SaleDate")),
            party_id=party.id,
            party_name=party.party_name,
            party_address=party.address,
            party_city=party.city,
            party_state=party.state,
            party_mobile=party.mobile,
            party_gstin=party.gstin,
            payment_mode="Credit",
            remarks=_clean_str(row.get("Remark"), 255),
            sub_total=_to_decimal(row.get("Total"), "0.00"),
            adj_amount=_to_decimal(row.get("Adjustment"), "0.00"),
            net_total=_to_decimal(row.get("SaleAmount"), "0.00"),
        )
        db.add(sale)
        db.flush()
        existing_sale_nos.add(bill_no)
        counts["sales"] += 1

        total_qty = Decimal("0.000")
        s_no = 1
        for d in sale_details_map.get(bill_no, []):
            iname = _clean_str(d.get("Item"), 150)
            item = item_by_name.get(iname.lower())
            if item is None:
                continue
            qty = _to_decimal(d.get("Qty"), "0.000")
            unit = _clean_str(d.get("Unit"), 32)
            if unit in ("", "0", "00"):
                unit = item.unit or "PCS"
            db.add(
                SaleItem(
                    sale_id=sale.id,
                    s_no=s_no,
                    item_id=item.id,
                    item_name=item.item_name,
                    unit=unit,
                    qty=qty,
                    rate=_to_decimal(d.get("Rate"), "0.00"),
                    amount=_to_decimal(d.get("ItemAmt"), "0.00"),
                )
            )
            total_qty += qty
            s_no += 1
            counts["sale_items"] += 1
        sale.total_qty = total_qty

    # Group PurDetails by PurNo
    pur_details_map: dict[str, list[dict[str, Any]]] = {}
    for d in tables.get("PurDetails", []):
        pno = _clean_str(d.get("PurNo"), 32)
        if pno:
            pur_details_map.setdefault(pno, []).append(d)

    # 5. PurMaster + PurDetails -> Purchase + PurchaseItem
    for row in tables.get("PurMaster", []):
        bill_no = _clean_str(row.get("PurNo"), 32)
        if not bill_no or bill_no in existing_pur_nos:
            continue
        party_name = _clean_str(row.get("PurParty"), 150)
        party = _find_party(party_name)
        if party is None:
            continue

        purchase = Purchase(
            bill_no=bill_no,
            bill_date=_parse_date(row.get("PurDate")),
            party_id=party.id,
            party_name=party.party_name,
            party_address=party.address,
            party_city=party.city,
            party_state=party.state,
            party_mobile=party.mobile,
            remarks=_clean_str(row.get("Remark"), 255),
            sub_total=_to_decimal(row.get("Total"), "0.00"),
            adj_amount=_to_decimal(row.get("Adjustment"), "0.00"),
            net_total=_to_decimal(row.get("PurAmount"), "0.00"),
        )
        db.add(purchase)
        db.flush()
        existing_pur_nos.add(bill_no)
        counts["purchases"] += 1

        total_qty = Decimal("0.000")
        s_no = 1
        for d in pur_details_map.get(bill_no, []):
            iname = _clean_str(d.get("Item"), 150)
            item = item_by_name.get(iname.lower())
            if item is None:
                continue
            qty = _to_decimal(d.get("Qty"), "0.000")
            db.add(
                PurchaseItem(
                    purchase_id=purchase.id,
                    s_no=s_no,
                    item_id=item.id,
                    item_name=item.item_name,
                    qty=qty,
                    rate=_to_decimal(d.get("Rate"), "0.00"),
                    amount=_to_decimal(d.get("ItemAmt"), "0.00"),
                )
            )
            total_qty += qty
            s_no += 1
            counts["purchase_items"] += 1
        purchase.total_qty = total_qty

    # 6. RecMaster -> Receipt
    for row in tables.get("RecMaster", []):
        rec_no = _clean_str(row.get("RecNo"), 32)
        if not rec_no or rec_no in existing_rec_nos:
            continue
        party_name = _clean_str(row.get("RecParty"), 150)
        party = _find_party(party_name)
        if party is None:
            continue
        db.add(
            Receipt(
                receipt_no=rec_no,
                receipt_date=_parse_date(row.get("RecDate")),
                party_id=party.id,
                party_name=party.party_name,
                amount=_to_decimal(row.get("RecAmount"), "0.00"),
                payment_mode="Cash",
                remark=_clean_str(row.get("Remark"), 255),
            )
        )
        existing_rec_nos.add(rec_no)
        counts["receipts"] += 1

    # 7. PayMaster -> Payment
    for row in tables.get("PayMaster", []):
        pay_no = _clean_str(row.get("PayNo"), 32)
        if not pay_no or pay_no in existing_pay_nos:
            continue
        party_name = _clean_str(row.get("PayParty"), 150)
        party = _find_party(party_name)
        if party is None:
            continue
        db.add(
            Payment(
                payment_no=pay_no,
                payment_date=_parse_date(row.get("PayDate")),
                party_id=party.id,
                party_name=party.party_name,
                amount=_to_decimal(row.get("PayAmount"), "0.00"),
                payment_mode="Cash",
                remark=_clean_str(row.get("Remark"), 255),
            )
        )
        existing_pay_nos.add(pay_no)
        counts["payments"] += 1

    db.commit()
    return counts
