"""Receipt Entry API router."""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Party, Receipt
from app.schemas import ReceiptCreate, ReceiptOut, ReceiptUpdate
from app.services.pdf_service import generate_voucher_pdf

router = APIRouter(prefix="/api/receipts", tags=["Receipts"])


@router.get("/next-no")
def get_next_receipt_no(db: Session = Depends(get_db)) -> dict:
    last_row = db.query(Receipt).order_by(Receipt.id.desc()).first()
    next_num = (last_row.id + 1) if last_row else 1
    return {"next_no": f"REC-{next_num:04d}"}


@router.get("", response_model=List[ReceiptOut])
def list_receipts(
    q: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    party_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Receipt)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Receipt.receipt_no.ilike(term), Receipt.party_name.ilike(term)))
    if date_from:
        query = query.filter(Receipt.receipt_date >= date_from)
    if date_to:
        query = query.filter(Receipt.receipt_date <= date_to)
    if party_id:
        query = query.filter(Receipt.party_id == party_id)
    return query.order_by(Receipt.id.desc()).all()


@router.get("/{receipt_id}", response_model=ReceiptOut)
def get_receipt(receipt_id: int, db: Session = Depends(get_db)):
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Receipt not found")
    return row


@router.post("", response_model=ReceiptOut, status_code=status.HTTP_201_CREATED)
def create_receipt(payload: ReceiptCreate, db: Session = Depends(get_db)):
    party = db.query(Party).filter(Party.id == payload.party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Selected party not found")
    row = Receipt(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Receipt No '{payload.receipt_no}' already exists")
    return row


@router.put("/{receipt_id}", response_model=ReceiptOut)
def update_receipt(receipt_id: int, payload: ReceiptUpdate, db: Session = Depends(get_db)):
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Receipt not found")
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Receipt No '{payload.receipt_no}' already exists")
    return row


@router.delete("/{receipt_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_receipt(receipt_id: int, db: Session = Depends(get_db)):
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Receipt not found")
    db.delete(row)
    db.commit()


@router.get("/{receipt_id}/pdf")
def download_receipt_pdf(receipt_id: int, db: Session = Depends(get_db)):
    row = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Receipt not found")
    pdf_path = generate_voucher_pdf(
        "Receipt Voucher",
        row.receipt_no,
        row.receipt_date,
        row.party_name,
        row.amount,
        row.payment_mode,
        row.remark,
    )
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=pdf_path.name)
