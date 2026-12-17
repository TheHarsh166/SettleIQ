import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.payment import GatewayTransaction, Payment


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'SUCCESS', 'FAILED')",
            name="ck_refunds_status",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_refunds_amount_positive",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("payments.id"), nullable=False, index=True
    )
    gateway_transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("gateway_transactions.id"), nullable=False, index=True
    )
    merchant_refund_id: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    payu_refund_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    payment: Mapped["Payment"] = relationship()
    gateway_transaction: Mapped["GatewayTransaction"] = relationship()
