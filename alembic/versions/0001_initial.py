"""initial: obligations + payments

Revision ID: 0001
Revises:
Create Date: 2026-07-06

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "obligations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column(
            "category",
            sa.Enum("subscription", "warranty", "bill", "insurance", name="category"),
            nullable=False,
        ),
        sa.Column(
            "recurrence",
            sa.Enum("monthly", "quarterly", "yearly", name="recurrence"),
            nullable=True,
        ),
        sa.Column("next_payment_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("active", "cancelled", "expired", name="status"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_obligations_next_payment_date",
        "obligations",
        ["next_payment_date"],
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("obligation_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column(
            "paid_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["obligation_id"], ["obligations.id"], ondelete="CASCADE"
        ),
    )
    op.create_index("ix_payments_obligation_id", "payments", ["obligation_id"])


def downgrade() -> None:
    op.drop_index("ix_payments_obligation_id", table_name="payments")
    op.drop_table("payments")
    op.drop_index("ix_obligations_next_payment_date", table_name="obligations")
    op.drop_table("obligations")
    sa.Enum(name="category").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="recurrence").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="status").drop(op.get_bind(), checkfirst=True)
