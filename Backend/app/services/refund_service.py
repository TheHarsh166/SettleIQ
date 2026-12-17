import hashlib
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import httpx
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.payment import GatewayTransaction, Payment
from app.models.refund import Refund
from app.schemas.refund import RefundCreate


class RefundNotFoundError(Exception):
    """Raised when a payment or refund is not found."""


class RefundValidationError(Exception):
    """Raised when a refund request violates business rules."""


class RefundGatewayError(Exception):
    """Raised when PayU refund API is misconfigured or unreachable."""


def _generate_merchant_refund_id() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:12].upper()
    return f"REF-{date_part}-{random_part}"


def _compute_postservice_hash(command: str, var1: str) -> str:
    raw = f"{settings.PAYU_MERCHANT_KEY}|{command}|{var1}|{settings.PAYU_MERCHANT_SALT}"
    return hashlib.sha512(raw.encode("utf-8")).hexdigest().lower()


def _recalculate_payment_status(db: Session, payment: Payment) -> None:
    total_refunded = db.execute(
        select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
            Refund.payment_id == payment.id,
            Refund.status == "SUCCESS",
        )
    ).scalar_one()

    if total_refunded >= payment.amount:
        payment.status = "REFUNDED"
    elif total_refunded > Decimal("0.00"):
        payment.status = "PARTIALLY_REFUNDED"
    else:
        payment.status = "SUCCESS"


def initiate_refund(
    db: Session,
    payment_id: uuid.UUID,
    payload: RefundCreate,
) -> Refund:
    if not settings.PAYU_MERCHANT_KEY or not settings.PAYU_MERCHANT_SALT:
        raise RefundGatewayError("PayU merchant credentials are not configured")

    payment = db.execute(
        select(Payment).where(Payment.id == payment_id).with_for_update()
    ).scalar_one_or_none()
    if payment is None:
        raise RefundNotFoundError("Payment not found")

    if payment.status not in {"SUCCESS", "PARTIALLY_REFUNDED"}:
        raise RefundValidationError(
            f"Payment in status '{payment.status}' cannot be refunded"
        )

    successful_attempt = db.execute(
        select(GatewayTransaction)
        .where(
            GatewayTransaction.payment_id == payment.id,
            GatewayTransaction.status == "SUCCESS",
        )
        .order_by(GatewayTransaction.created_at.desc())
    ).scalar_one_or_none()
    if successful_attempt is None or not successful_attempt.payu_transaction_id:
        raise RefundValidationError("No captured PayU transaction found for payment")

    reserved_amount = db.execute(
        select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
            Refund.payment_id == payment.id,
            Refund.status.in_(["SUCCESS", "PENDING"]),
        )
    ).scalar_one()

    remaining = payment.amount - reserved_amount
    if payload.amount > remaining:
        raise RefundValidationError(
            f"Refund amount {payload.amount} exceeds remaining refundable amount {remaining}"
        )

    refund = Refund(
        payment_id=payment.id,
        gateway_transaction_id=successful_attempt.id,
        merchant_refund_id=_generate_merchant_refund_id(),
        payu_refund_id=None,
        amount=payload.amount,
        status="PENDING",
    )
    try:
        db.add(refund)
        db.commit()
        db.refresh(refund)
    except SQLAlchemyError:
        db.rollback()
        raise

    command = "cancel_refund_transaction"
    var1 = successful_attempt.payu_transaction_id
    form_data = {
        "key": settings.PAYU_MERCHANT_KEY,
        "command": command,
        "var1": var1,
        "var2": refund.merchant_refund_id,
        "var3": f"{refund.amount:.2f}",
        "hash": _compute_postservice_hash(command, var1),
    }

    try:
        resp = httpx.post(str(settings.PAYU_INFO_URL), data=form_data, timeout=10.0)
        resp.raise_for_status()
        body = resp.json()
    except (httpx.HTTPError, ValueError):
        # Keep refund as PENDING so status verification can reconcile safely
        return refund

    if str(body.get("status")) == "1":
        request_id = body.get("request_id")
        if request_id:
            refund.payu_refund_id = str(request_id)
    else:
        refund.status = "FAILED"

    try:
        db.commit()
        db.refresh(refund)
    except SQLAlchemyError:
        db.rollback()
        raise

    return refund


def check_refund_status(
    db: Session,
    refund_id: uuid.UUID,
) -> Refund:
    if not settings.PAYU_MERCHANT_KEY or not settings.PAYU_MERCHANT_SALT:
        raise RefundGatewayError("PayU merchant credentials are not configured")

    refund = db.execute(
        select(Refund).where(Refund.id == refund_id).with_for_update()
    ).scalar_one_or_none()
    if refund is None:
        raise RefundNotFoundError("Refund not found")

    if refund.status in {"SUCCESS", "FAILED"}:
        return refund

    if not refund.payu_refund_id:
        return refund

    command = "check_action_status"
    var1 = refund.payu_refund_id
    form_data = {
        "key": settings.PAYU_MERCHANT_KEY,
        "command": command,
        "var1": var1,
        "hash": _compute_postservice_hash(command, var1),
    }

    try:
        resp = httpx.post(str(settings.PAYU_INFO_URL), data=form_data, timeout=10.0)
        resp.raise_for_status()
        body = resp.json()
    except (httpx.HTTPError, ValueError):
        return refund

    raw_status = str(body.get("status", "")).lower()
    tx_details = body.get("transaction_details") or {}
    detail_status = ""
    if isinstance(tx_details, dict) and refund.payu_refund_id in tx_details:
        detail_status = str(tx_details[refund.payu_refund_id].get("status", "")).lower()

    effective = detail_status or raw_status
    if effective in {"success", "refunded"}:
        refund.status = "SUCCESS"
    elif effective in {"failure", "failed"}:
        refund.status = "FAILED"
    else:
        refund.status = "PENDING"

    payment = db.execute(
        select(Payment).where(Payment.id == refund.payment_id).with_for_update()
    ).scalar_one_or_none()
    if payment is not None:
        db.flush()
        _recalculate_payment_status(db, payment)

    try:
        db.commit()
        db.refresh(refund)
    except SQLAlchemyError:
        db.rollback()
        raise

    return refund


def list_refunds_for_payment(
    db: Session,
    payment_id: uuid.UUID,
) -> list[Refund] | None:
    exists = db.execute(
        select(Payment.id).where(Payment.id == payment_id)
    ).scalar_one_or_none()
    if exists is None:
        return None

    stmt = (
        select(Refund)
        .where(Refund.payment_id == payment_id)
        .order_by(Refund.created_at.desc(), Refund.id.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_refund_by_id(
    db: Session,
    refund_id: uuid.UUID,
) -> Refund | None:
    return db.execute(select(Refund).where(Refund.id == refund_id)).scalar_one_or_none()
