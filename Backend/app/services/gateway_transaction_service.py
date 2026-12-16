import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.payment import GatewayTransaction, Payment


def _generate_merchant_transaction_id() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:12].upper()
    return f"TXN-{date_part}-{random_part}"


def create_gateway_attempt(
    db: Session,
    payment_id: uuid.UUID,
) -> GatewayTransaction | None:
    payment = db.execute(
        select(Payment).where(Payment.id == payment_id)
    ).scalar_one_or_none()
    if payment is None:
        return None

    attempt = GatewayTransaction(
        payment_id=payment.id,
        merchant_transaction_id=_generate_merchant_transaction_id(),
        payu_transaction_id=None,
        amount=payment.amount,
        currency=payment.currency,
        status="PENDING",
    )
    try:
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
        return attempt
    except SQLAlchemyError:
        db.rollback()
        raise


def list_gateway_attempts_for_payment(
    db: Session,
    payment_id: uuid.UUID,
) -> list[GatewayTransaction] | None:
    payment_exists = db.execute(
        select(Payment.id).where(Payment.id == payment_id)
    ).scalar_one_or_none()
    if payment_exists is None:
        return None

    stmt = (
        select(GatewayTransaction)
        .where(GatewayTransaction.payment_id == payment_id)
        .order_by(
            GatewayTransaction.created_at.desc(),
            GatewayTransaction.id.desc(),
        )
    )
    return list(db.execute(stmt).scalars().all())


def get_gateway_attempt_by_id(
    db: Session,
    attempt_id: uuid.UUID,
) -> GatewayTransaction | None:
    stmt = select(GatewayTransaction).where(GatewayTransaction.id == attempt_id)
    return db.execute(stmt).scalar_one_or_none()
