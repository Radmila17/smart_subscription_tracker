import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Numeric, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Category(str, PyEnum):
    subscription = "subscription"
    warranty = "warranty"
    bill = "bill"
    insurance = "insurance"


class Recurrence(str, PyEnum):
    monthly = "monthly"
    quarterly = "quarterly"
    yearly = "yearly"


class Status(str, PyEnum):
    active = "active"
    cancelled = "cancelled"
    expired = "expired"


class Base(DeclarativeBase):
    pass


class Obligation(Base):
    __tablename__ = "obligations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3))
    category: Mapped[Category] = mapped_column(Enum(Category, name="category"))
    recurrence: Mapped[Recurrence | None] = mapped_column(
        Enum(Recurrence, name="recurrence"), nullable=True
    )
    next_payment_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[Status] = mapped_column(
        Enum(Status, name="status"), default=Status.active
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    payments: Mapped[list["Payment"]] = relationship(
        back_populates="obligation", passive_deletes=True
    )


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    obligation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("obligations.id", ondelete="CASCADE"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3))
    paid_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    obligation: Mapped[Obligation] = relationship(back_populates="payments")
