"""Item Master API router."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Item
from app.schemas import ItemCreate, ItemOut, ItemUpdate

router = APIRouter(prefix="/api/items", tags=["Items"])


@router.get("/next-code")
def get_next_item_code(db: Session = Depends(get_db)) -> dict:
    last_item = db.query(Item).order_by(Item.id.desc()).first()
    next_num = (last_item.id + 1) if last_item else 1
    return {"next_code": f"ITM-{next_num:04d}"}


@router.get("", response_model=List[ItemOut])
def list_items(q: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    query = db.query(Item)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Item.item_code.ilike(term), Item.item_name.ilike(term)))
    return query.order_by(Item.item_name.asc(), Item.id.asc()).all()


@router.get("/{item_id}", response_model=ItemOut)
def get_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


@router.post("", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
def create_item(payload: ItemCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    if not data.get("item_code"):
        last_item = db.query(Item).order_by(Item.id.desc()).first()
        next_num = (last_item.id + 1) if last_item else 1
        data["item_code"] = f"ITM-{next_num:04d}"
    item = Item(**data)
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Item code '{data['item_code']}' already exists")
    return item


@router.put("/{item_id}", response_model=ItemOut)
def update_item(item_id: int, payload: ItemUpdate, db: Session = Depends(get_db)):
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    data = payload.model_dump()
    if not data.get("item_code"):
        data["item_code"] = item.item_code
    for field, value in data.items():
        setattr(item, field, value)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Item code '{data['item_code']}' already exists")
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    try:
        db.delete(item)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot delete item referenced in existing sales")
