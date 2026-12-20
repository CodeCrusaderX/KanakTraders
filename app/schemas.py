"""Pydantic schemas for request validation and API responses."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoryBase(BaseModel):
    category_name: str = Field(..., min_length=1, max_length=120)
    remark: str = Field(default="", max_length=255)

    @field_validator("category_name")
    @classmethod
    def strip_category_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Category name cannot be blank")
        return cleaned


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(CategoryBase):
    pass


class CategoryOut(CategoryBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class ItemBase(BaseModel):
    item_code: Optional[str] = Field(default=None, max_length=32)
    item_name: str = Field(..., min_length=1, max_length=150)
    category_id: Optional[int] = None
    unit: str = Field(default="PCS", min_length=1, max_length=32)
    sale_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    purchase_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    opening_stock: Decimal = Field(default=Decimal("0.00"), ge=0)
    remark: str = Field(default="", max_length=255)

    @field_validator("item_name", "unit")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("item_code")
    @classmethod
    def strip_optional_code(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class ItemCreate(ItemBase):
    pass


class ItemUpdate(ItemBase):
    pass


class ItemOut(ItemBase):
    id: int
    category_name: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class PartyBase(BaseModel):
    party_code: Optional[str] = Field(default=None, max_length=32)
    party_name: str = Field(..., min_length=1, max_length=150)
    address: str = Field(default="", max_length=255)
    address2: str = Field(default="", max_length=255)
    city: str = Field(default="", max_length=120)
    state: str = Field(default="", max_length=120)
    city_state: str = Field(default="", max_length=120)
    mobile: str = Field(default="", max_length=20)
    gstin: str = Field(default="", max_length=20)
    opening_debit: Decimal = Field(default=Decimal("0.00"))
    opening_credit: Decimal = Field(default=Decimal("0.00"))
    opening_balance: Decimal = Field(default=Decimal("0.00"))
    party_type: str = Field(default="Customer", min_length=1, max_length=32)
    remark: str = Field(default="", max_length=255)
    whatsapp_opt_in: bool = Field(default=True)

    @field_validator("party_name", "party_type")
    @classmethod
    def strip_required(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("party_code")
    @classmethod
    def strip_optional_party_code(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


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
    party_city: str = Field(default="", max_length=120)
    party_state: str = Field(default="", max_length=120)
    party_mobile: str = Field(default="", max_length=20)
    party_gstin: str = Field(default="", max_length=20)
    payment_mode: str = Field(default="Cash", min_length=1, max_length=32)
    remarks: str = Field(default="", max_length=255)
    remark: str | None = Field(default="", max_length=255)
    adj_amount: Decimal = Field(default=Decimal("0.00"))
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    items: List[SaleItemIn] = Field(..., min_length=1)


class SaleCreate(SaleBase):
    bill_no: str | None = Field(default=None, max_length=32)


class SaleUpdate(SaleBase):
    pass


class SaleOut(BaseModel):
    id: int
    bill_no: str
    bill_date: date
    party_id: int
    party_name: str
    party_address: str
    party_city: str
    party_state: str
    party_mobile: str
    party_gstin: str
    payment_mode: str
    remarks: str
    remark: str | None = ""
    total_qty: Decimal
    sub_total: Decimal
    adj_amount: Decimal
    discount_amount: Decimal
    other_charges: Decimal
    net_total: Decimal
    items: List[SaleItemOut]
    model_config = ConfigDict(from_attributes=True)


class PurchaseItemIn(BaseModel):
    s_no: int = Field(..., ge=1)
    item_id: int = Field(..., ge=1)
    item_name: str = Field(..., min_length=1, max_length=150)
    qty: Decimal = Field(..., gt=0)
    rate: Decimal = Field(..., ge=0)


class PurchaseItemOut(PurchaseItemIn):
    id: int
    amount: Decimal
    model_config = ConfigDict(from_attributes=True)


class PurchaseBase(BaseModel):
    bill_no: str = Field(..., min_length=1, max_length=32)
    bill_date: date
    party_id: int = Field(..., ge=1)
    party_name: str = Field(..., min_length=1, max_length=150)
    party_address: str = Field(default="", max_length=255)
    party_city: str = Field(default="", max_length=120)
    party_state: str = Field(default="", max_length=120)
    party_mobile: str = Field(default="", max_length=20)
    remarks: str = Field(default="", max_length=255)
    remark: str | None = Field(default="", max_length=255)
    adj_amount: Decimal = Field(default=Decimal("0.00"))
    items: List[PurchaseItemIn] = Field(..., min_length=1)


class PurchaseCreate(PurchaseBase):
    bill_no: str | None = Field(default=None, max_length=32)


class PurchaseUpdate(PurchaseBase):
    pass


class PurchaseOut(BaseModel):
    id: int
    bill_no: str
    bill_date: date
    party_id: int
    party_name: str
    party_address: str
    party_city: str
    party_state: str
    party_mobile: str
    remarks: str
    remark: str | None = ""
    total_qty: Decimal
    sub_total: Decimal
    adj_amount: Decimal
    net_total: Decimal
    items: List[PurchaseItemOut]
    model_config = ConfigDict(from_attributes=True)


class ReceiptBase(BaseModel):
    receipt_no: str = Field(..., min_length=1, max_length=32)
    receipt_date: date
    party_id: int = Field(..., ge=1)
    party_name: str = Field(..., min_length=1, max_length=150)
    amount: Decimal = Field(..., gt=0)
    payment_mode: str = Field(default="Cash", min_length=1, max_length=32)
    remark: str = Field(default="", max_length=255)


class ReceiptCreate(ReceiptBase):
    receipt_no: str | None = Field(default=None, max_length=32)


class ReceiptUpdate(ReceiptBase):
    pass


class ReceiptOut(ReceiptBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class PaymentBase(BaseModel):
    payment_no: str = Field(..., min_length=1, max_length=32)
    payment_date: date
    party_id: int = Field(..., ge=1)
    party_name: str = Field(..., min_length=1, max_length=150)
    amount: Decimal = Field(..., gt=0)
    payment_mode: str = Field(default="Cash", min_length=1, max_length=32)
    remark: str = Field(default="", max_length=255)


class PaymentCreate(PaymentBase):
    payment_no: str | None = Field(default=None, max_length=32)


class PaymentUpdate(PaymentBase):
    pass


class PaymentOut(PaymentBase):
    id: int
    model_config = ConfigDict(from_attributes=True)
