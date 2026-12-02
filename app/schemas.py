"""Pydantic schemas for request validation and API responses."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ItemBase(BaseModel):
    item_code: str = Field(..., min_length=1, max_length=32)
    item_name: str = Field(..., min_length=1, max_length=150)
    unit: str = Field(default="PCS", min_length=1, max_length=32)
    sale_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    purchase_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    opening_stock: Decimal = Field(default=Decimal("0.000"), ge=0)

    @field_validator("item_code", "item_name", "unit")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class ItemCreate(ItemBase):
    pass


class ItemUpdate(ItemBase):
    pass


class ItemOut(ItemBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class PartyBase(BaseModel):
    party_code: str = Field(..., min_length=1, max_length=32)
    party_name: str = Field(..., min_length=1, max_length=150)
    address: str = Field(default="", max_length=255)
    city_state: str = Field(default="", max_length=120)
    mobile: str = Field(default="", max_length=20)
    gstin: str = Field(default="", max_length=20)
    opening_balance: Decimal = Field(default=Decimal("0.00"))
    party_type: str = Field(default="Customer", min_length=1, max_length=32)

    @field_validator("party_code", "party_name", "party_type")
    @classmethod
    def strip_required(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class PartyCreate(PartyBase):
    pass


class PartyUpdate(PartyBase):
    pass


class PartyOut(PartyBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class SaleItemIn(BaseModel):
    s_no: int = Field(..., ge=1)
    item_id: int = Field(..., ge=1)
    item_name: str = Field(..., min_length=1, max_length=150)
    unit: str = Field(default="PCS", min_length=1, max_length=32)
    qty: Decimal = Field(..., gt=0)
    rate: Decimal = Field(..., ge=0)


class SaleItemOut(SaleItemIn):
    id: int
    amount: Decimal
    model_config = ConfigDict(from_attributes=True)


class SaleBase(BaseModel):
    bill_no: str = Field(..., min_length=1, max_length=32)
    bill_date: date
    party_id: int = Field(..., ge=1)
    party_name: str = Field(..., min_length=1, max_length=150)
    party_address: str = Field(default="", max_length=255)
    party_mobile: str = Field(default="", max_length=20)
    party_gstin: str = Field(default="", max_length=20)
    payment_mode: str = Field(default="Cash", min_length=1, max_length=32)
    remarks: str = Field(default="", max_length=255)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    items: List[SaleItemIn] = Field(..., min_length=1)


class SaleCreate(SaleBase):
    pass


class SaleUpdate(SaleBase):
    pass


class SaleOut(BaseModel):
    id: int
    bill_no: str
    bill_date: date
    party_id: int
    party_name: str
    party_address: str
    party_mobile: str
    party_gstin: str
    payment_mode: str
    remarks: str
    total_qty: Decimal
    sub_total: Decimal
    discount_amount: Decimal
    other_charges: Decimal
    net_total: Decimal
    items: List[SaleItemOut]
    model_config = ConfigDict(from_attributes=True)
