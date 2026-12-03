"""Sale Form API router including Delivery Challan and Challan Rate PDFs."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Party, Sale, SaleItem
from app.schemas import SaleCreate, SaleOut, SaleUpdate
from app.services.pdf_service import generate_report_pdf, generate_sale_pdf

router = APIRouter(prefix="/api/sales", tags=["Sales"])


def _compute_totals(payload: SaleCreate | SaleUpdate) -> tuple[Decimal, Decimal, Decimal, list[SaleItem]]:
    total_qty = Decimal("0.000")
    sub_total = Decimal("0.00")
    line_models: list[SaleItem] = []

    for idx, line in enumerate(payload.items, start=1):
        amount = (line.qty * line.rate).quantize(Decimal("0.01"))
        total_qty += line.qty
        sub_total += amount
        line_models.append(
            SaleItem(
                s_no=idx,
                item_id=line.item_id,
                item_name=line.item_name,
                unit=line.unit,
                qty=line.qty,
                rate=line.rate,
                amount=amount,
            )
        )

    net_total = (sub_total + payload.adj_amount - payload.discount_amount + payload.other_charges).quantize(Decimal("0.01"))
    if net_total < 0:
        net_total = Decimal("0.00")
    return total_qty, sub_total, net_total, line_models


@router.get("/next-bill-no")
def get_next_bill_no(db: Session = Depends(get_db)) -> dict:
    last_sale = db.query(Sale).order_by(Sale.id.desc()).first()
    next_num = (last_sale.id + 1) if last_sale else 1
    return {"next_bill_no": f"KT-{next_num:04d}"}


@router.get("", response_model=List[SaleOut])
def list_sales(
    q: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    party_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Sale).options(joinedload(Sale.items))
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Sale.bill_no.ilike(term), Sale.party_name.ilike(term)))
    if date_from:
        query = query.filter(Sale.bill_date >= date_from)
    if date_to:
        query = query.filter(Sale.bill_date <= date_to)
    if party_id:
        query = query.filter(Sale.party_id == party_id)
    return query.order_by(Sale.id.desc()).all()


@router.get("/report/pdf")
def download_sale_report_pdf(
    q: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    party_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Sale)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Sale.bill_no.ilike(term), Sale.party_name.ilike(term)))
    if date_from:
        query = query.filter(Sale.bill_date >= date_from)
    if date_to:
        query = query.filter(Sale.bill_date <= date_to)
    if party_id:
        query = query.filter(Sale.party_id == party_id)
    rows = query.order_by(Sale.bill_date.asc(), Sale.id.asc()).all()
    pdf_path = generate_report_pdf("Sale Report", rows, date_from=date_from, date_to=date_to)
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=pdf_path.name)


@router.get("/{sale_id}", response_model=SaleOut)
def get_sale(sale_id: int, db: Session = Depends(get_db)):
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale bill not found")
    return sale


@router.post("", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
def create_sale(payload: SaleCreate, db: Session = Depends(get_db)):
    party = db.query(Party).filter(Party.id == payload.party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Selected party not found")

    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    sale = Sale(
        bill_no=payload.bill_no.strip(),
        bill_date=payload.bill_date,
        party_id=payload.party_id,
        party_name=payload.party_name.strip(),
        party_address=payload.party_address.strip(),
        party_city=payload.party_city.strip(),
        party_state=payload.party_state.strip(),
        party_mobile=payload.party_mobile.strip(),
        party_gstin=payload.party_gstin.strip(),
        payment_mode=payload.payment_mode.strip(),
        remarks=payload.remarks.strip(),
        total_qty=total_qty,
        sub_total=sub_total,
        adj_amount=payload.adj_amount,
        discount_amount=payload.discount_amount,
        other_charges=payload.other_charges,
        net_total=net_total,
        items=line_models,
    )
    db.add(sale)
    try:
        db.commit()
        db.refresh(sale)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Bill No '{payload.bill_no}' already exists")
    return db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale.id).first()


@router.put("/{sale_id}", response_model=SaleOut)
def update_sale(sale_id: int, payload: SaleUpdate, db: Session = Depends(get_db)):
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale bill not found")

    total_qty, sub_total, net_total, line_models = _compute_totals(payload)
    sale.bill_no = payload.bill_no.strip()
    sale.bill_date = payload.bill_date
    sale.party_id = payload.party_id
    sale.party_name = payload.party_name.strip()
    sale.party_address = payload.party_address.strip()
    sale.party_city = payload.party_city.strip()
    sale.party_state = payload.party_state.strip()
    sale.party_mobile = payload.party_mobile.strip()
    sale.party_gstin = payload.party_gstin.strip()
    sale.payment_mode = payload.payment_mode.strip()
    sale.remarks = payload.remarks.strip()
    sale.total_qty = total_qty
    sale.sub_total = sub_total
    sale.adj_amount = payload.adj_amount
    sale.discount_amount = payload.discount_amount
    sale.other_charges = payload.other_charges
    sale.net_total = net_total

    sale.items.clear()
    db.flush()
    sale.items.extend(line_models)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Bill No '{payload.bill_no}' already exists")
    return db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale.id).first()


@router.delete("/{sale_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sale(sale_id: int, db: Session = Depends(get_db)):
    sale = db.query(Sale).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale bill not found")
    db.delete(sale)
    db.commit()


@router.get("/{sale_id}/pdf/{mode}")
def download_sale_pdf(
    sale_id: int,
    mode: Literal["delivery_challan", "challan_rate", "d_challan", "rate_bill"],
    db: Session = Depends(get_db),
):
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale bill not found")
    pdf_path = generate_sale_pdf(sale, mode)
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
    )
