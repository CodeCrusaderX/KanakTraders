"""Purchase Form & Purchase Report API router."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Party, Purchase, PurchaseItem
from app.schemas import PurchaseCreate, PurchaseOut, PurchaseUpdate
from app.services.pdf_service import generate_purchase_pdf, generate_report_pdf

router = APIRouter(prefix="/api/purchases", tags=["Purchases"])


def _compute_totals(payload: PurchaseCreate | PurchaseUpdate) -> tuple[Decimal, Decimal, Decimal, list[PurchaseItem]]:
    total_qty = Decimal("0.000")
    sub_total = Decimal("0.00")
    line_models: list[PurchaseItem] = []

    for idx, line in enumerate(payload.items, start=1):
        amount = (line.qty * line.rate).quantize(Decimal("0.01"))
        total_qty += line.qty
        sub_total += amount
        line_models.append(
            PurchaseItem(
                s_no=idx,
                item_id=line.item_id,
                item_name=line.item_name,
                qty=line.qty,
                rate=line.rate,
                amount=amount,
            )
        )

    net_total = (sub_total + payload.adj_amount).quantize(Decimal("0.01"))
    if net_total < 0:
        net_total = Decimal("0.00")
    return total_qty, sub_total, net_total, line_models


@router.get("/next-bill-no")
def get_next_bill_no(db: Session = Depends(get_db)) -> dict:
    last_row = db.query(Purchase).order_by(Purchase.id.desc()).first()
    next_num = (last_row.id + 1) if last_row else 1
    return {"next_bill_no": f"PUR-{next_num:04d}"}


@router.get("", response_model=List[PurchaseOut])
def list_purchases(
    q: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    party_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Purchase).options(joinedload(Purchase.items))
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Purchase.bill_no.ilike(term), Purchase.party_name.ilike(term)))
    if date_from:
        query = query.filter(Purchase.bill_date >= date_from)
    if date_to:
        query = query.filter(Purchase.bill_date <= date_to)
    if party_id:
        query = query.filter(Purchase.party_id == party_id)
    return query.order_by(Purchase.id.desc()).all()


@router.get("/report/pdf")
def download_purchase_report_pdf(
    q: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    party_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Purchase)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Purchase.bill_no.ilike(term), Purchase.party_name.ilike(term)))
    if date_from:
        query = query.filter(Purchase.bill_date >= date_from)
    if date_to:
        query = query.filter(Purchase.bill_date <= date_to)
    if party_id:
        query = query.filter(Purchase.party_id == party_id)
    rows = query.order_by(Purchase.bill_date.asc(), Purchase.id.asc()).all()
    pdf_path = generate_report_pdf("Purchase Report", rows, date_from=date_from, date_to=date_to)
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=pdf_path.name)


@router.get("/{purchase_id}", response_model=PurchaseOut)
def get_purchase(purchase_id: int, db: Session = Depends(get_db)):
    purchase = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase bill not found")
    return purchase


@router.post("", response_model=PurchaseOut, status_code=status.HTTP_201_CREATED)
def create_purchase(payload: PurchaseCreate, db: Session = Depends(get_db)):
    party = db.query(Party).filter(Party.id == payload.party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Selected party not found")

    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    purchase = Purchase(
        bill_no=payload.bill_no.strip(),
        bill_date=payload.bill_date,
        party_id=payload.party_id,
        party_name=payload.party_name.strip(),
        party_address=payload.party_address.strip(),
        party_city=payload.party_city.strip(),
        party_state=payload.party_state.strip(),
        party_mobile=payload.party_mobile.strip(),
        remarks=payload.remarks.strip(),
        total_qty=total_qty,
        sub_total=sub_total,
        adj_amount=payload.adj_amount,
        net_total=net_total,
        items=line_models,
    )
    db.add(purchase)
    try:
        db.commit()
        db.refresh(purchase)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Bill No '{payload.bill_no}' already exists")
    return db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase.id).first()


@router.put("/{purchase_id}", response_model=PurchaseOut)
def update_purchase(purchase_id: int, payload: PurchaseUpdate, db: Session = Depends(get_db)):
    purchase = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase bill not found")

    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    purchase.bill_no = payload.bill_no.strip()
    purchase.bill_date = payload.bill_date
    purchase.party_id = payload.party_id
    purchase.party_name = payload.party_name.strip()
    purchase.party_address = payload.party_address.strip()
    purchase.party_city = payload.party_city.strip()
    purchase.party_state = payload.party_state.strip()
    purchase.party_mobile = payload.party_mobile.strip()
    purchase.remarks = payload.remarks.strip()
    purchase.total_qty = total_qty
    purchase.sub_total = sub_total
    purchase.adj_amount = payload.adj_amount
    purchase.net_total = net_total

    purchase.items.clear()
    db.flush()
    purchase.items.extend(line_models)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Bill No '{payload.bill_no}' already exists")
    return db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase.id).first()


@router.delete("/{purchase_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_purchase(purchase_id: int, db: Session = Depends(get_db)):
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase bill not found")
    db.delete(purchase)
    db.commit()


@router.get("/{purchase_id}/pdf")
def download_purchase_pdf(purchase_id: int, db: Session = Depends(get_db)):
    purchase = db.query(Purchase).options(joinedload(Purchase.items)).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase bill not found")
    pdf_path = generate_purchase_pdf(purchase)
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=pdf_path.name)
