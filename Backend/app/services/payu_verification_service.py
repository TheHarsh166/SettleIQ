import hashlib
import hmac
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.payment import GatewayTransaction, Payment


class PayUVerificationError(Exception):
    """Raised when PayU response signature or payload validation fails."""


class PayUNotFoundError(Exception):
    """Raised when the referenced GatewayTransaction or Payment does not exist."""


class PayUConflictError(Exception):
    """Raised when an incoming status conflicts with an already-finalized attempt."""


def verify_payu_reverse_hash(
    *,
    salt: str,
    status: str,
    email: str,
    firstname: str,
    productinfo: str,
    amount: str,
    txnid: str,
    key: str,
    received_hash: str,
    udf1: str = "",
    udf2: str = "",
    udf3: str = "",
    udf4: str = "",
    udf5: str = "",
    additional_charges: str = "",
) -> bool:
    """Verify PayU Hosted Checkout reverse SHA-512 hash using constant-time comparison.

    Official PayU reverse sequence:
    sha512(SALT|status||||||udf5|udf4|udf3|udf2|udf1|email|firstname|productinfo|amount|txnid|key)
    If additionalCharges is present, it is prepended with a pipe.
    """
    if not received_hash or not salt:
        return False

    base_seq = (
        f"{salt}|{status}||||||{udf5}|{udf4}|{udf3}|{udf2}|{udf1}|"
        f"{email}|{firstname}|{productinfo}|{amount}|{txnid}|{key}"
    )
    raw = f"{additional_charges}|{base_seq}" if additional_charges else base_seq
    expected_hash = hashlib.sha512(raw.encode("utf-8")).hexdigest().lower()
    return hmac.compare_digest(expected_hash, received_hash.strip().lower())


def _map_payu_status(payu_status: str) -> str:
    normalized = payu_status.strip().lower()
    if normalized == "success":
        return "SUCCESS"
    if normalized in {"failure", "failed"}:
        return "FAILED"
    # Conservative handling for pending, in-progress, or unknown statuses
    return "PENDING"


def process_payu_response(
    db: Session,
    payload: dict[str, str],
) -> dict[str, str]:
    key = payload.get("key", "")
    txnid = payload.get("txnid", "")
    amount_raw = payload.get("amount", "")
    payu_status = payload.get("status", "")
    received_hash = payload.get("hash", "")
    mihpayid = payload.get("mihpayid") or None

    if not txnid or not amount_raw or not payu_status or not received_hash:
        raise PayUVerificationError("Missing required PayU response fields")

    if not settings.PAYU_MERCHANT_KEY or not settings.PAYU_MERCHANT_SALT:
        raise PayUVerificationError("PayU merchant credentials are not configured")

    if key != settings.PAYU_MERCHANT_KEY:
        raise PayUVerificationError("Merchant key mismatch")

    is_valid = verify_payu_reverse_hash(
        salt=settings.PAYU_MERCHANT_SALT,
        status=payu_status,
        email=payload.get("email", ""),
        firstname=payload.get("firstname", ""),
        productinfo=payload.get("productinfo", ""),
        amount=amount_raw,
        txnid=txnid,
        key=key,
        received_hash=received_hash,
        udf1=payload.get("udf1", ""),
        udf2=payload.get("udf2", ""),
        udf3=payload.get("udf3", ""),
        udf4=payload.get("udf4", ""),
        udf5=payload.get("udf5", ""),
        additional_charges=payload.get("additionalCharges", ""),
    )
    if not is_valid:
        raise PayUVerificationError("Invalid PayU reverse hash")

    try:
        response_amount = Decimal(amount_raw)
    except InvalidOperation:
        raise PayUVerificationError("Invalid amount format")

    attempt = db.execute(
        select(GatewayTransaction)
        .where(GatewayTransaction.merchant_transaction_id == txnid)
        .with_for_update()
    ).scalar_one_or_none()
    if attempt is None:
        raise PayUNotFoundError("Gateway transaction not found")

    if response_amount != attempt.amount:
        raise PayUVerificationError("Amount mismatch")

    target_status = _map_payu_status(payu_status)

    # Idempotency: identical status already recorded
    if attempt.status == target_status:
        return {
            "status": attempt.status,
            "txnid": attempt.merchant_transaction_id,
            "idempotent": "true",
        }

    # Prevent overwriting a finalized attempt with a conflicting status
    if attempt.status in {"SUCCESS", "FAILED"}:
        raise PayUConflictError(
            f"Attempt already finalized as {attempt.status}; cannot overwrite with {target_status}"
        )

    payment = None
    if attempt.payment_id is not None:
        payment = db.execute(
            select(Payment)
            .where(Payment.id == attempt.payment_id)
            .with_for_update()
        ).scalar_one_or_none()

    try:
        if mihpayid:
            attempt.payu_transaction_id = mihpayid
        attempt.status = target_status
        if payment is not None and target_status in {"SUCCESS", "FAILED"}:
            payment.status = target_status
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    return {
        "status": attempt.status,
        "txnid": attempt.merchant_transaction_id,
        "idempotent": "false",
    }
