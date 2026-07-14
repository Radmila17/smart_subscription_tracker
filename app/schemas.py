from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import Category, Recurrence, Status

Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Currency = Annotated[
    str, Field(pattern=r"^[A-Z]{3}$", description="ISO 4217", examples=["RUB"])
]


class ObligationCreate(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=255, examples=["Яндекс.Плюс"])]
    amount: Amount
    currency: Currency
    category: Category
    recurrence: Recurrence | None = None
    next_payment_date: date


class ObligationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    amount: Decimal
    currency: str
    category: Category
    recurrence: Recurrence | None
    next_payment_date: date
    status: Status
    created_at: datetime
    updated_at: datetime


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    obligation_id: UUID
    amount: Decimal
    currency: str
    paid_at: datetime


class ObligationCreateResponse(BaseModel):
    obligation: ObligationOut
    warning: str | None = None


class PayResponse(BaseModel):
    obligation: ObligationOut
    payment: PaymentOut


class RenewalAlert(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    next_payment_date: date
    amount: Decimal
    currency: str


class UpcomingResponse(BaseModel):
    obligations: list[ObligationOut]
    totals: dict[str, Decimal]
    renewal_alerts: list[RenewalAlert]
