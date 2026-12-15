import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.exception import ExceptionOccurrence
    from app.models.payment import GatewayTransaction, Payment
    from app.models.settlement import SettlementRecord


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ReconciliationRun(Base):
    __tablename__ = "reconciliation_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'FAILED')",
            name="ck_reconciliation_runs_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    total_results: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    matched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    exception_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    results: Mapped[list["ReconciliationResult"]] = relationship(back_populates="run")


class ReconciliationResult(Base):
    __tablename__ = "reconciliation_results"
    __table_args__ = (
        CheckConstraint(
            "result_status IN ("
            "'MATCHED', 'MISMATCHED', 'MISSING_GATEWAY', "
            "'MISSING_SETTLEMENT', 'UNKNOWN_GATEWAY', "
            "'UNKNOWN_SETTLEMENT', 'DUPLICATE'"
            ")",
            name="ck_reconciliation_results_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("reconciliation_runs.id"), nullable=False, index=True
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("payments.id"), nullable=True, index=True
    )
    gateway_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("gateway_transactions.id"), nullable=True, index=True
    )
    settlement_record_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("settlement_records.id"), nullable=True, index=True
    )
    result_status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    expected_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    actual_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    run: Mapped["ReconciliationRun"] = relationship(back_populates="results")
    payment: Mapped["Payment | None"] = relationship(
        back_populates="reconciliation_results"
    )
    gateway_transaction: Mapped["GatewayTransaction | None"] = relationship(
        back_populates="reconciliation_results"
    )
    settlement_record: Mapped["SettlementRecord | None"] = relationship(
        back_populates="reconciliation_results"
    )
    exception_occurrences: Mapped[list["ExceptionOccurrence"]] = relationship(
        back_populates="reconciliation_result"
    )
