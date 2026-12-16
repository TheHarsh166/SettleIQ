import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.payment import Payment
from app.schemas.payu import (
    PayUCheckoutParams,
    PayUInitiateRequest,
    PayUInitiateResponse,
)
from app.services import gateway_transaction_service


class PayUConfigError(Exception):
    """Raised when PayU merchant credentials are not configured."""


class InvalidPaymentStateError(Exception):
    """Raised when a payment cannot be initiated in its current state."""


def generate_payu_hash(
    *,
    key: str,
    txnid: str,
    amount: str,
    productinfo: str,
    firstname: str,
    email: str,
    salt: str,
    udf1: str = "",
    udf2: str = "",
    udf3: str = "",
    udf4: str = "",
    udf5: str = "",
) -> str:
    """Compute PayU Hosted Checkout SHA-512 request hash.

    Official PayU sequence:
    sha512(key|txnid|amount|productinfo|firstname|email|udf1|udf2|udf3|udf4|udf5||||||SALT)
    """
    raw = (
        f"{key}|{txnid}|{amount}|{productinfo}|{firstname}|{email}|"
        f"{udf1}|{udf2}|{udf3}|{udf4}|{udf5}||||||{salt}"
    )
    return hashlib.sha512(raw.encode("utf-8")).hexdigest().lower()


def initiate_payu_checkout(
    db: Session,
    payment_id: uuid.UUID,
    payload: PayUInitiateRequest,
) -> PayUInitiateResponse | None:
    if not settings.PAYU_MERCHANT_KEY or not settings.PAYU_MERCHANT_SALT:
        raise PayUConfigError("PayU merchant credentials are not configured")

    payment = db.execute(
        select(Payment).where(Payment.id == payment_id)
    ).scalar_one_or_none()
    if payment is None:
        return None

    if payment.status != "PENDING":
        raise InvalidPaymentStateError(
            f"Payment in status '{payment.status}' cannot be initiated"
        )

    attempt = gateway_transaction_service.create_gateway_attempt(db, payment.id)
    if attempt is None:
        return None

    amount_str = f"{payment.amount:.2f}"
    checkout_hash = generate_payu_hash(
        key=settings.PAYU_MERCHANT_KEY,
        txnid=attempt.merchant_transaction_id,
        amount=amount_str,
        productinfo=payload.productinfo,
        firstname=payload.firstname,
        email=str(payload.email),
        salt=settings.PAYU_MERCHANT_SALT,
    )

    params = PayUCheckoutParams(
        key=settings.PAYU_MERCHANT_KEY,
        txnid=attempt.merchant_transaction_id,
        amount=amount_str,
        productinfo=payload.productinfo,
        firstname=payload.firstname,
        email=str(payload.email),
        phone=payload.phone,
        surl=str(settings.PAYU_SUCCESS_URL),
        furl=str(settings.PAYU_FAILURE_URL),
        hash=checkout_hash,
    )

    return PayUInitiateResponse(
        payment_id=payment.id,
        attempt_id=attempt.id,
        checkout_url=str(settings.PAYU_CHECKOUT_URL),
        params=params,
    )
