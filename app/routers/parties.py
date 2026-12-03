"""Party Master API router."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Party
from app.schemas import PartyCreate, PartyOut, PartyUpdate

router = APIRouter(prefix="/api/parties", tags=["Parties"])


@router.get("/next-code")
def get_next_party_code(db: Session = Depends(get_db)) -> dict:
    last_party = db.query(Party).order_by(Party.id.desc()).first()
    next_num = (last_party.id + 1) if last_party else 1
    return {"next_code": f"PTY-{next_num:04d}"}


@router.get("", response_model=List[PartyOut])
def list_parties(q: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    query = db.query(Party)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Party.party_code.ilike(term),
                Party.party_name.ilike(term),
                Party.mobile.ilike(term),
                Party.city.ilike(term),
                Party.state.ilike(term),
                Party.city_state.ilike(term),
            )
        )
    return query.order_by(Party.party_name.asc(), Party.id.asc()).all()


@router.get("/{party_id}", response_model=PartyOut)
def get_party(party_id: int, db: Session = Depends(get_db)):
    party = db.query(Party).filter(Party.id == party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Party not found")
    return party


@router.post("", response_model=PartyOut, status_code=status.HTTP_201_CREATED)
def create_party(payload: PartyCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    if not data.get("party_code"):
        last_party = db.query(Party).order_by(Party.id.desc()).first()
        next_num = (last_party.id + 1) if last_party else 1
        data["party_code"] = f"PTY-{next_num:04d}"
    party = Party(**data)
    db.add(party)
    try:
        db.commit()
        db.refresh(party)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Party code '{data['party_code']}' already exists")
    return party


@router.put("/{party_id}", response_model=PartyOut)
def update_party(party_id: int, payload: PartyUpdate, db: Session = Depends(get_db)):
    party = db.query(Party).filter(Party.id == party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Party not found")
    data = payload.model_dump()
    if not data.get("party_code"):
        data["party_code"] = party.party_code
    for field, value in data.items():
        setattr(party, field, value)
    try:
        db.commit()
        db.refresh(party)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Party code '{data['party_code']}' already exists")
    return party


@router.delete("/{party_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_party(party_id: int, db: Session = Depends(get_db)):
    party = db.query(Party).filter(Party.id == party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Party not found")
    try:
        db.delete(party)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot delete party referenced in existing sales")
