import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.payment import Payment
from app.schemas.payment import PaymentCreate


def _generate_merchant_reference() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:12].upper()
    return f"PAY-{date_part}-{random_part}"


def create_payment(db: Session, payload: PaymentCreate) -> Payment:
    payment = Payment(
        merchant_reference=_generate_merchant_reference(),
        amount=payload.amount,
        currency=payload.currency,
        status="PENDING",
    )
    try:
        db.add(payment)
        db.commit()
        db.refresh(payment)
        return payment
    except SQLAlchemyError:
        db.rollback()
        raise


def get_payment_by_id(db: Session, payment_id: uuid.UUID) -> Payment | None:
    stmt = select(Payment).where(Payment.id == payment_id)
    return db.execute(stmt).scalar_one_or_none()


def list_payments(
    db: Session,
    offset: int = 0,
    limit: int = 20,
) -> list[Payment]:
    safe_offset = max(offset, 0)
    safe_limit = min(max(limit, 1), 100)
    stmt = (
        select(Payment)
        .order_by(Payment.created_at.desc(), Payment.id.desc())
        .offset(safe_offset)
        .limit(safe_limit)
    )
    return list(db.execute(stmt).scalars().all())
