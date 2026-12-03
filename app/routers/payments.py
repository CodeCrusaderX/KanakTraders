"""Payment Entry API router."""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Party, Payment
from app.schemas import PaymentCreate, PaymentOut, PaymentUpdate
from app.services.pdf_service import generate_voucher_pdf

router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.get("/next-no")
def get_next_payment_no(db: Session = Depends(get_db)) -> dict:
    last_row = db.query(Payment).order_by(Payment.id.desc()).first()
    next_num = (last_row.id + 1) if last_row else 1
    return {"next_no": f"PAY-{next_num:04d}"}


@router.get("", response_model=List[PaymentOut])
def list_payments(
    q: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    party_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Payment)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Payment.payment_no.ilike(term), Payment.party_name.ilike(term)))
    if date_from:
        query = query.filter(Payment.payment_date >= date_from)
    if date_to:
        query = query.filter(Payment.payment_date <= date_to)
    if party_id:
        query = query.filter(Payment.party_id == party_id)
    return query.order_by(Payment.id.desc()).all()


@router.get("/{payment_id}", response_model=PaymentOut)
def get_payment(payment_id: int, db: Session = Depends(get_db)):
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Payment not found")
    return row


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(payload: PaymentCreate, db: Session = Depends(get_db)):
    party = db.query(Party).filter(Party.id == payload.party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Selected party not found")
    row = Payment(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Payment No '{payload.payment_no}' already exists")
    return row


@router.put("/{payment_id}", response_model=PaymentOut)
def update_payment(payment_id: int, payload: PaymentUpdate, db: Session = Depends(get_db)):
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Payment not found")
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Payment No '{payload.payment_no}' already exists")
    return row


@router.delete("/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payment(payment_id: int, db: Session = Depends(get_db)):
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Payment not found")
    db.delete(row)
    db.commit()


@router.get("/{payment_id}/pdf")
def download_payment_pdf(payment_id: int, db: Session = Depends(get_db)):
    row = db.query(Payment).filter(Payment.id == payment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Payment not found")
    pdf_path = generate_voucher_pdf(
        "Payment Voucher",
        row.payment_no,
        row.payment_date,
        row.party_name,
        row.amount,
        row.payment_mode,
        row.remark,
    )
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=pdf_path.name)
