import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.investigation import InvestigationRun
    from app.models.reconciliation import ReconciliationResult


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Exception(Base):
    __tablename__ = "exceptions"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_exceptions_severity",
        ),
        CheckConstraint(
            "status IN ('OPEN', 'INVESTIGATING', 'RESOLVED', 'DISMISSED')",
            name="ck_exceptions_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    fingerprint: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    exception_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="OPEN", index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    occurrences: Mapped[list["ExceptionOccurrence"]] = relationship(
        back_populates="exception"
    )
    history: Mapped[list["ExceptionHistory"]] = relationship(back_populates="exception")
    investigation_runs: Mapped[list["InvestigationRun"]] = relationship(
        back_populates="exception"
    )


class ExceptionOccurrence(Base):
    __tablename__ = "exception_occurrences"
    __table_args__ = (
        UniqueConstraint(
            "exception_id",
            "reconciliation_result_id",
            name="uq_exception_occurrences_exception_result",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    exception_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("exceptions.id"), nullable=False, index=True
    )
    reconciliation_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("reconciliation_results.id"), nullable=False, index=True
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    exception: Mapped["Exception"] = relationship(back_populates="occurrences")
    reconciliation_result: Mapped["ReconciliationResult"] = relationship(
        back_populates="exception_occurrences"
    )


class ExceptionHistory(Base):
    __tablename__ = "exception_history"
    __table_args__ = (
        CheckConstraint(
            "changed_by IN ('SYSTEM', 'OPERATOR', 'AGENT')",
            name="ck_exception_history_changed_by",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    exception_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("exceptions.id"), nullable=False, index=True
    )
    old_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    old_severity: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_severity: Mapped[str | None] = mapped_column(String(20), nullable=True)
    changed_by: Mapped[str] = mapped_column(String(20), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    exception: Mapped["Exception"] = relationship(back_populates="history")
