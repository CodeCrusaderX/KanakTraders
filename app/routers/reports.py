"""Ledger and Stock Report routes for Kanak Traders."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from flask import Blueprint, jsonify, request
from sqlalchemy import func

from app.models import Category, Item, Party, Payment, Purchase, PurchaseItem, Receipt, Sale, SaleItem
from app.routers._helpers import ApiError, get_db_session as get_db
from app.services.pdf_service import (
    generate_all_item_stock_pdf,
    generate_all_party_balance_pdf,
    generate_item_statement_pdf,
    generate_parties_by_city_pdf,
    generate_party_statement_pdf,
    generate_purchase_details_pdf,
    generate_sale_details_pdf,
)

bp = Blueprint("reports", __name__, url_prefix="/api/reports")


def _parse_date(val: Optional[str]) -> Optional[date]:
    if not val or not val.strip():
        return None
    try:
        return date.fromisoformat(val.strip())
    except ValueError as exc:
        raise ApiError(422, f"Invalid date format: {val}. Expected YYYY-MM-DD.") from exc


def _fmt2(val: Decimal | float | int) -> str:
    return f"{Decimal(val):.2f}"


def _build_party_statement_data(
    party_id: int,
    from_date: Optional[date],
    to_date: Optional[date],
    db=None,
) -> dict[str, Any]:
    if db is None:
        db = get_db()
    party = db.get(Party, party_id)
    if not party:
        raise ApiError(404, "Party not found")

    opening = Decimal(party.opening_debit or 0) - Decimal(party.opening_credit or 0)
    txns: list[tuple[date, int, int, str, str, Decimal, Decimal, str]] = []

    for s in db.query(Sale).filter(Sale.party_id == party_id).all():
        txns.append((s.bill_date, 1, s.id, "Sale", s.bill_no, Decimal(s.net_total or 0), Decimal("0.00"), s.remark or ""))

    for p in db.query(Purchase).filter(Purchase.party_id == party_id).all():
        txns.append((p.bill_date, 2, p.id, "Purchase", p.bill_no, Decimal("0.00"), Decimal(p.net_total or 0), p.remark or ""))

    for r in db.query(Receipt).filter(Receipt.party_id == party_id).all():
        txns.append((r.receipt_date, 3, r.id, "Receipt", r.receipt_no, Decimal("0.00"), Decimal(r.amount or 0), r.remark or ""))

    for pay in db.query(Payment).filter(Payment.party_id == party_id).all():
        txns.append((pay.payment_date, 4, pay.id, "Payment", pay.payment_no, Decimal(pay.amount or 0), Decimal("0.00"), pay.remark or ""))

    txns.sort(key=lambda t: (t[0], t[1], t[2]))

    effective_opening = opening
    filtered_rows: list[dict[str, str]] = []
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")

    for txn_date, _order, _tid, txn_type, ref_no, debit, credit, remark in txns:
        if from_date and txn_date < from_date:
            effective_opening += debit - credit
            continue
        if to_date and txn_date > to_date:
            continue
        filtered_rows.append(
            {
                "date": txn_date.isoformat(),
                "type": txn_type,
                "ref_no": ref_no,
                "remark": remark,
                "debit": _fmt2(debit),
                "credit": _fmt2(credit),
                "running_balance": "0.00",
            }
        )
        total_debit += debit
        total_credit += credit

    running = effective_opening
    for row in filtered_rows:
        running += Decimal(row["debit"]) - Decimal(row["credit"])
        row["running_balance"] = _fmt2(running)

    return {
        "party": {
            "id": party.id,
            "party_name": party.party_name,
            "city": party.city or "",
            "mobile": party.mobile or "",
        },
        "from_date": from_date.isoformat() if from_date else "",
        "to_date": to_date.isoformat() if to_date else "",
        "opening_balance": _fmt2(effective_opening),
        "closing_balance": _fmt2(running),
        "total_debit": _fmt2(total_debit),
        "total_credit": _fmt2(total_credit),
        "rows": filtered_rows,
    }


def _build_all_party_balances_data() -> dict[str, Any]:
    db = get_db()
    parties = db.query(Party).order_by(func.lower(Party.party_name).asc()).all()

    sale_totals = dict(db.query(Sale.party_id, func.coalesce(func.sum(Sale.net_total), 0)).group_by(Sale.party_id).all())
    receipt_totals = dict(db.query(Receipt.party_id, func.coalesce(func.sum(Receipt.amount), 0)).group_by(Receipt.party_id).all())
    purchase_totals = dict(db.query(Purchase.party_id, func.coalesce(func.sum(Purchase.net_total), 0)).group_by(Purchase.party_id).all())
    payment_totals = dict(db.query(Payment.party_id, func.coalesce(func.sum(Payment.amount), 0)).group_by(Payment.party_id).all())

    rows: list[dict[str, Any]] = []
    grand_total = Decimal("0.00")
    s_no = 1
    for p in parties:
        op = Decimal(p.opening_debit or 0) - Decimal(p.opening_credit or 0)
        tot_sale = Decimal(sale_totals.get(p.id, 0) or 0)
        tot_rec = Decimal(receipt_totals.get(p.id, 0) or 0)
        tot_pur = Decimal(purchase_totals.get(p.id, 0) or 0)
        tot_pay = Decimal(payment_totals.get(p.id, 0) or 0)

        cur_bal = op + tot_sale - tot_rec - tot_pur + tot_pay
        grand_total += cur_bal
        rows.append(
            {
                "s_no": s_no,
                "party_id": p.id,
                "party_name": p.party_name,
                "city": p.city or "",
                "mobile": p.mobile or "",
                "opening_balance": _fmt2(op),
                "total_sale": _fmt2(tot_sale),
                "total_receipt": _fmt2(tot_rec),
                "total_purchase": _fmt2(tot_pur),
                "total_payment": _fmt2(tot_pay),
                "current_balance": _fmt2(cur_bal),
            }
        )
        s_no += 1

    return {"rows": rows, "total_balance": _fmt2(grand_total)}


def _build_item_statement_data(
    item_id: int,
    from_date: Optional[date],
    to_date: Optional[date],
) -> dict[str, Any]:
    db = get_db()
    item = db.get(Item, item_id)
    if not item:
        raise ApiError(404, "Item not found")

    opening = Decimal(item.opening_stock or 0)
    txns: list[tuple[date, int, int, str, str, str, Decimal, Decimal]] = []

    pur_rows = (
        db.query(PurchaseItem, Purchase)
        .join(Purchase, PurchaseItem.purchase_id == Purchase.id)
        .filter(PurchaseItem.item_id == item_id)
        .all()
    )
    for pi, pur in pur_rows:
        txns.append((pur.bill_date, 1, pur.id, "Purchase", pur.bill_no, pur.party_name, Decimal(pi.qty or 0), Decimal("0.00")))

    sale_rows = (
        db.query(SaleItem, Sale)
        .join(Sale, SaleItem.sale_id == Sale.id)
        .filter(SaleItem.item_id == item_id)
        .all()
    )
    for si, sale in sale_rows:
        txns.append((sale.bill_date, 2, sale.id, "Sale", sale.bill_no, sale.party_name, Decimal("0.00"), Decimal(si.qty or 0)))

    txns.sort(key=lambda t: (t[0], t[1], t[2]))

    effective_opening = opening
    filtered_rows: list[dict[str, str]] = []
    total_in = Decimal("0.00")
    total_out = Decimal("0.00")

    for txn_date, _order, _tid, txn_type, bill_no, party_name, in_qty, out_qty in txns:
        if from_date and txn_date < from_date:
            effective_opening += in_qty - out_qty
            continue
        if to_date and txn_date > to_date:
            continue
        filtered_rows.append(
            {
                "date": txn_date.isoformat(),
                "type": txn_type,
                "bill_no": bill_no,
                "party_name": party_name,
                "in_qty": _fmt2(in_qty),
                "out_qty": _fmt2(out_qty),
                "running_stock": "0.00",
            }
        )
        total_in += in_qty
        total_out += out_qty

    running = effective_opening
    for row in filtered_rows:
        running += Decimal(row["in_qty"]) - Decimal(row["out_qty"])
        row["running_stock"] = _fmt2(running)

    return {
        "item": {
            "id": item.id,
            "item_name": item.item_name,
            "unit": item.unit or "",
        },
        "from_date": from_date.isoformat() if from_date else "",
        "to_date": to_date.isoformat() if to_date else "",
        "opening_stock": _fmt2(effective_opening),
        "closing_stock": _fmt2(running),
        "total_in": _fmt2(total_in),
        "total_out": _fmt2(total_out),
        "rows": filtered_rows,
    }


def _build_all_item_stock_data(category_id: Optional[int] = None) -> dict[str, Any]:
    db = get_db()
    cat_map = {c.id: c.category_name for c in db.query(Category).all()}
    query = db.query(Item)
    if category_id is not None:
        query = query.filter(Item.category_id == category_id)
    items = query.order_by(func.lower(Item.item_name).asc()).all()

    pur_totals = dict(db.query(PurchaseItem.item_id, func.coalesce(func.sum(PurchaseItem.qty), 0)).group_by(PurchaseItem.item_id).all())
    sale_totals = dict(db.query(SaleItem.item_id, func.coalesce(func.sum(SaleItem.qty), 0)).group_by(SaleItem.item_id).all())

    grouped_map: dict[str, list[dict[str, Any]]] = {}
    raw_totals: dict[str, dict[str, Decimal]] = {}
    grand_op = Decimal("0")
    grand_pur = Decimal("0")
    grand_sold = Decimal("0")
    grand_cur = Decimal("0")

    for it in items:
        cat_name = cat_map.get(it.category_id, "Uncategorized") if it.category_id else "Uncategorized"
        op = Decimal(it.opening_stock or 0)
        tot_pur = Decimal(pur_totals.get(it.id, 0) or 0)
        tot_sold = Decimal(sale_totals.get(it.id, 0) or 0)
        cur_stock = op + tot_pur - tot_sold

        grand_op += op
        grand_pur += tot_pur
        grand_sold += tot_sold
        grand_cur += cur_stock

        if cat_name not in grouped_map:
            grouped_map[cat_name] = []
            raw_totals[cat_name] = {
                "op": Decimal("0"),
                "pur": Decimal("0"),
                "sold": Decimal("0"),
                "cur": Decimal("0"),
            }
        raw_totals[cat_name]["op"] += op
        raw_totals[cat_name]["pur"] += tot_pur
        raw_totals[cat_name]["sold"] += tot_sold
        raw_totals[cat_name]["cur"] += cur_stock

        grouped_map[cat_name].append(
            {
                "item_id": it.id,
                "item_name": it.item_name,
                "category_name": cat_name,
                "opening_stock": _fmt2(op),
                "total_purchased": _fmt2(tot_pur),
                "total_sold": _fmt2(tot_sold),
                "current_stock": _fmt2(cur_stock),
            }
        )

    rows: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = []
    s_no = 1
    for cat_name in sorted(grouped_map.keys(), key=lambda c: c.lower()):
        cat_items = grouped_map[cat_name]
        for item_dict in cat_items:
            item_dict["s_no"] = s_no
            rows.append(item_dict)
            s_no += 1
        t = raw_totals[cat_name]
        groups.append(
            {
                "category_name": cat_name,
                "subtotal": {
                    "opening_stock": _fmt2(t["op"]),
                    "purchased": _fmt2(t["pur"]),
                    "sold": _fmt2(t["sold"]),
                    "current_stock": _fmt2(t["cur"]),
                },
                "items": cat_items,
            }
        )

    selected_category = cat_map.get(category_id, "All Categories") if category_id is not None else "All Categories"
    return {
        "category_name": selected_category,
        "rows": rows,
        "groups": groups,
        "grand_total": {
            "opening_stock": _fmt2(grand_op),
            "purchased": _fmt2(grand_pur),
            "sold": _fmt2(grand_sold),
            "current_stock": _fmt2(grand_cur),
        },
    }


@bp.get("/party-statement")
def get_party_statement():
    party_id_raw = request.args.get("party_id")
    if not party_id_raw:
        raise ApiError(422, "party_id is required")
    try:
        party_id = int(party_id_raw)
    except ValueError as exc:
        raise ApiError(422, "party_id must be an integer") from exc

    from_date = _parse_date(request.args.get("from_date"))
    to_date = _parse_date(request.args.get("to_date"))
    return jsonify(_build_party_statement_data(party_id, from_date, to_date))


@bp.get("/party-statement/pdf")
def get_party_statement_pdf():
    party_id_raw = request.args.get("party_id")
    if not party_id_raw:
        raise ApiError(422, "party_id is required")
    try:
        party_id = int(party_id_raw)
    except ValueError as exc:
        raise ApiError(422, "party_id must be an integer") from exc

    from_date = _parse_date(request.args.get("from_date"))
    to_date = _parse_date(request.args.get("to_date"))
    data = _build_party_statement_data(party_id, from_date, to_date)
    pdf_path = generate_party_statement_pdf(data)
    return jsonify({"filename": pdf_path.name, "url": f"/api/reports/{pdf_path.name}"})


def _sort_party_balances(data: dict, sort_by: str) -> dict:
    if sort_by == "high_to_low":
        data["rows"] = sorted(data["rows"], key=lambda r: float(r.get("current_balance", 0)), reverse=True)
    elif sort_by == "low_to_high":
        data["rows"] = sorted(data["rows"], key=lambda r: float(r.get("current_balance", 0)))
    return data


@bp.get("/party-balances")
def get_party_balances():
    sort_by = request.args.get("sort", "name")
    return jsonify(_sort_party_balances(_build_all_party_balances_data(), sort_by))


@bp.get("/party-balances/pdf")
def get_party_balances_pdf():
    sort_by = request.args.get("sort", "name")
    data = _sort_party_balances(_build_all_party_balances_data(), sort_by)
    pdf_path = generate_all_party_balance_pdf(data)
    return jsonify({"filename": pdf_path.name, "url": f"/api/reports/{pdf_path.name}"})


@bp.get("/item-statement")
def get_item_statement():
    item_id_raw = request.args.get("item_id")
    if not item_id_raw:
        raise ApiError(422, "item_id is required")
    try:
        item_id = int(item_id_raw)
    except ValueError as exc:
        raise ApiError(422, "item_id must be an integer") from exc

    from_date = _parse_date(request.args.get("from_date"))
    to_date = _parse_date(request.args.get("to_date"))
    return jsonify(_build_item_statement_data(item_id, from_date, to_date))


@bp.get("/item-statement/pdf")
def get_item_statement_pdf():
    item_id_raw = request.args.get("item_id")
    if not item_id_raw:
        raise ApiError(422, "item_id is required")
    try:
        item_id = int(item_id_raw)
    except ValueError as exc:
        raise ApiError(422, "item_id must be an integer") from exc

    from_date = _parse_date(request.args.get("from_date"))
    to_date = _parse_date(request.args.get("to_date"))
    data = _build_item_statement_data(item_id, from_date, to_date)
    pdf_path = generate_item_statement_pdf(data)
    return jsonify({"filename": pdf_path.name, "url": f"/api/reports/{pdf_path.name}"})


def _parse_optional_int(val: Optional[str], field: str) -> Optional[int]:
    if not val or not val.strip():
        return None
    try:
        return int(val)
    except ValueError as exc:
        raise ApiError(422, f"{field} must be an integer") from exc


def _sort_item_stock(data: dict, sort_by: str) -> dict:
    if sort_by in ("high_to_low", "low_to_high"):
        rev = sort_by == "high_to_low"
        data["rows"] = sorted(data.get("rows", []), key=lambda r: float(r.get("current_stock", 0)), reverse=rev)
        for grp in data.get("groups", []):
            grp["items"] = sorted(grp.get("items", []), key=lambda r: float(r.get("current_stock", 0)), reverse=rev)
        data["groups"] = sorted(
            data.get("groups", []),
            key=lambda g: float(g.get("subtotal", {}).get("current_stock", 0)),
            reverse=rev,
        )
    return data


@bp.get("/item-stock")
def get_item_stock():
    category_id = _parse_optional_int(request.args.get("category_id"), "category_id")
    sort_by = request.args.get("sort", "name")
    return jsonify(_sort_item_stock(_build_all_item_stock_data(category_id), sort_by))


@bp.get("/item-stock/pdf")
def get_item_stock_pdf():
    category_id = _parse_optional_int(request.args.get("category_id"), "category_id")
    sort_by = request.args.get("sort", "name")
    data = _sort_item_stock(_build_all_item_stock_data(category_id), sort_by)
    pdf_path = generate_all_item_stock_pdf(data)
    return jsonify({"filename": pdf_path.name, "url": f"/api/reports/{pdf_path.name}"})


def _build_parties_by_city_data(city: Optional[str] = None) -> dict[str, Any]:
    db = get_db()
    all_cities_raw = db.query(Party.city).filter(Party.city.isnot(None)).distinct().all()
    cities = sorted({c[0].strip() for c in all_cities_raw if c[0] and c[0].strip()}, key=lambda s: s.lower())

    query = db.query(Party).order_by(func.lower(Party.party_name).asc())
    city_clean = (city or "").strip()
    if city_clean:
        query = query.filter(func.lower(func.trim(Party.city)) == city_clean.lower())
    parties = query.all()

    sale_totals = dict(db.query(Sale.party_id, func.coalesce(func.sum(Sale.net_total), 0)).group_by(Sale.party_id).all())
    receipt_totals = dict(db.query(Receipt.party_id, func.coalesce(func.sum(Receipt.amount), 0)).group_by(Receipt.party_id).all())
    purchase_totals = dict(db.query(Purchase.party_id, func.coalesce(func.sum(Purchase.net_total), 0)).group_by(Purchase.party_id).all())
    payment_totals = dict(db.query(Payment.party_id, func.coalesce(func.sum(Payment.amount), 0)).group_by(Payment.party_id).all())

    rows: list[dict[str, Any]] = []
    grand_total = Decimal("0.00")
    for idx, p in enumerate(parties, start=1):
        op = Decimal(p.opening_debit or 0) - Decimal(p.opening_credit or 0)
        tot_sale = Decimal(sale_totals.get(p.id, 0) or 0)
        tot_rec = Decimal(receipt_totals.get(p.id, 0) or 0)
        tot_pur = Decimal(purchase_totals.get(p.id, 0) or 0)
        tot_pay = Decimal(payment_totals.get(p.id, 0) or 0)
        cur_bal = op + tot_sale - tot_rec - tot_pur + tot_pay
        grand_total += cur_bal
        rows.append(
            {
                "s_no": idx,
                "party_id": p.id,
                "party_name": p.party_name,
                "address": p.address or "",
                "city": p.city or "",
                "state": p.state or "",
                "mobile": p.mobile or "",
                "current_balance": _fmt2(cur_bal),
            }
        )

    return {"city": city_clean, "cities": cities, "rows": rows, "total_balance": _fmt2(grand_total)}


@bp.get("/parties-by-city")
def get_parties_by_city():
    city = request.args.get("city", "").strip()
    return jsonify(_build_parties_by_city_data(city))


@bp.get("/parties-by-city/pdf")
def get_parties_by_city_pdf():
    city = request.args.get("city", "").strip()
    data = _build_parties_by_city_data(city)
    pdf_path = generate_parties_by_city_pdf(data)
    return jsonify({"filename": pdf_path.name, "url": f"/api/reports/{pdf_path.name}"})


def _build_tx_details_data(
    model_cls,
    item_cls,
    fk_col,
    bill_no: str,
    date_from: Optional[date],
    date_to: Optional[date],
    party_id: Optional[int],
    item_id: Optional[int] = None,
    mode: str = "date_party_item",
) -> dict[str, Any]:
    db = get_db()
    q = db.query(item_cls, model_cls).join(model_cls, fk_col == model_cls.id)
    if bill_no:
        q = q.filter(model_cls.bill_no.ilike(f"%{bill_no}%"))
    if date_from:
        q = q.filter(model_cls.bill_date >= date_from)
    if date_to:
        q = q.filter(model_cls.bill_date <= date_to)
    if party_id is not None:
        q = q.filter(model_cls.party_id == party_id)
    if item_id is not None:
        q = q.filter(item_cls.item_id == item_id)

    q = q.order_by(
        model_cls.party_name.asc(),
        item_cls.item_name.asc(),
        model_cls.bill_date.asc(),
        model_cls.id.asc(),
        item_cls.id.asc(),
    )
    records = q.all()

    rows: list[dict[str, str]] = []
    total_qty = Decimal("0.00")
    total_amount = Decimal("0.00")
    total_adj = Decimal("0.00")
    seen_tx_ids: set[int] = set()
    for it, tx in records:
        if tx.id not in seen_tx_ids:
            seen_tx_ids.add(tx.id)
            total_adj += Decimal(tx.adj_amount or 0)
        qty = Decimal(it.qty or 0)
        rate = Decimal(it.rate or 0)
        amount = Decimal(it.amount or 0)
        total_qty += qty
        total_amount += amount
        rows.append(
            {
                "bill_date": tx.bill_date.isoformat(),
                "bill_no": tx.bill_no,
                "party_name": tx.party_name or "",
                "item_name": it.item_name or "",
                "qty": _fmt2(qty),
                "rate": _fmt2(rate),
                "amount": _fmt2(amount),
            }
        )

    party_name = ""
    if party_id is not None:
        party = db.get(Party, party_id)
        if party:
            party_name = party.party_name

    item_name = ""
    if item_id is not None:
        item = db.get(Item, item_id)
        if item:
            item_name = item.item_name

    net_total = total_amount + total_adj
    return {
        "mode": mode,
        "bill_no": bill_no,
        "date_from": date_from.isoformat() if date_from else "",
        "date_to": date_to.isoformat() if date_to else "",
        "party_name": party_name,
        "item_name": item_name,
        "rows": rows,
        "total_qty": _fmt2(total_qty),
        "total_amount": _fmt2(total_amount),
        "total_adj": _fmt2(total_adj),
        "net_total": _fmt2(net_total),
    }


def _parse_tx_detail_filters() -> tuple[str, Optional[date], Optional[date], Optional[int], Optional[int], str]:
    bill_no = request.args.get("bill_no", "").strip()
    date_from = _parse_date(request.args.get("date_from") or request.args.get("from_date"))
    date_to = _parse_date(request.args.get("date_to") or request.args.get("to_date"))
    party_id = _parse_optional_int(request.args.get("party_id"), "party_id")
    item_id = _parse_optional_int(request.args.get("item_id"), "item_id")
    mode = (request.args.get("mode") or "date_party_item").strip()
    return bill_no, date_from, date_to, party_id, item_id, mode


@bp.get("/sale-details")
def get_sale_details():
    bill_no, date_from, date_to, party_id, item_id, mode = _parse_tx_detail_filters()
    return jsonify(_build_tx_details_data(Sale, SaleItem, SaleItem.sale_id, bill_no, date_from, date_to, party_id, item_id, mode))


@bp.get("/sale-details/pdf")
def get_sale_details_pdf():
    bill_no, date_from, date_to, party_id, item_id, mode = _parse_tx_detail_filters()
    data = _build_tx_details_data(Sale, SaleItem, SaleItem.sale_id, bill_no, date_from, date_to, party_id, item_id, mode)
    pdf_path = generate_sale_details_pdf(data)
    return jsonify({"filename": pdf_path.name, "url": f"/api/reports/{pdf_path.name}"})


@bp.get("/purchase-details")
def get_purchase_details():
    bill_no, date_from, date_to, party_id, item_id, mode = _parse_tx_detail_filters()
    return jsonify(_build_tx_details_data(Purchase, PurchaseItem, PurchaseItem.purchase_id, bill_no, date_from, date_to, party_id, item_id, mode))


@bp.get("/purchase-details/pdf")
def get_purchase_details_pdf():
    bill_no, date_from, date_to, party_id, item_id, mode = _parse_tx_detail_filters()
    data = _build_tx_details_data(Purchase, PurchaseItem, PurchaseItem.purchase_id, bill_no, date_from, date_to, party_id, item_id, mode)
    pdf_path = generate_purchase_details_pdf(data)
    return jsonify({"filename": pdf_path.name, "url": f"/api/reports/{pdf_path.name}"})
