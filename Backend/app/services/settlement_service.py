import csv
import hashlib
import io
import re
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.settlement import SettlementBatch, SettlementRecord
from app.schemas.settlement import SettlementRowError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
CHUNK_SIZE = 64 * 1024  # 64 KB
REQUIRED_COLUMNS = {
    "gateway_transaction_reference",
    "merchant_reference",
    "gross_amount",
    "fee_amount",
    "tax_amount",
    "net_amount",
    "currency",
    "settled_at",
}
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


class SettlementValidationError(Exception):
    """Raised when the uploaded file is empty, too large, or malformed."""


class SettlementDuplicateError(Exception):
    """Raised when an identical settlement file has already been ingested."""


def _generate_batch_reference() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:10].upper()
    return f"BATCH-{date_part}-{random_part}"


def _parse_non_negative_decimal(value: str | None, field_name: str) -> Decimal:
    if value is None or value.strip() == "":
        raise ValueError(f"Missing {field_name}")
    try:
        dec = Decimal(value.strip())
    except InvalidOperation:
        raise ValueError(f"Invalid decimal for {field_name}: '{value}'")
    if dec < Decimal("0"):
        raise ValueError(f"{field_name} must be non-negative")
    return dec


def _parse_currency(value: str | None) -> str:
    if value is None or not CURRENCY_RE.match(value.strip()):
        raise ValueError(f"Invalid 3-letter uppercase currency: '{value}'")
    return value.strip()


def _parse_settled_at(value: str | None) -> datetime:
    if value is None or value.strip() == "":
        raise ValueError("Missing settled_at")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        raise ValueError(f"Invalid ISO datetime for settled_at: '{value}'")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


async def _read_upload_with_limit(file: UploadFile) -> tuple[bytes, str]:
    hasher = hashlib.sha256()
    chunks: list[bytes] = []
    total_bytes = 0

    while True:
        chunk = await file.read(CHUNK_SIZE)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise SettlementValidationError(
                f"File exceeds maximum allowed size of {MAX_UPLOAD_BYTES} bytes"
            )
        hasher.update(chunk)
        chunks.append(chunk)

    if total_bytes == 0:
        raise SettlementValidationError("Uploaded file is empty")

    return b"".join(chunks), hasher.hexdigest()


async def ingest_settlement_csv(
    db: Session,
    file: UploadFile,
) -> tuple[SettlementBatch, list[SettlementRowError]]:
    raw_bytes, file_hash = await _read_upload_with_limit(file)

    existing = db.execute(
        select(SettlementBatch).where(SettlementBatch.file_hash == file_hash)
    ).scalar_one_or_none()
    if existing is not None:
        raise SettlementDuplicateError(
            f"Duplicate settlement file (matches batch {existing.batch_reference})"
        )

    try:
        text_content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SettlementValidationError("File must be valid UTF-8 encoded CSV")

    reader = csv.DictReader(io.StringIO(text_content))
    if not reader.fieldnames:
        raise SettlementValidationError("CSV header row is missing")

    normalized_headers = {h.strip() for h in reader.fieldnames if h}
    missing_cols = REQUIRED_COLUMNS - normalized_headers
    if missing_cols:
        raise SettlementValidationError(
            f"Missing required CSV columns: {', '.join(sorted(missing_cols))}"
        )

    batch = SettlementBatch(
        batch_reference=_generate_batch_reference(),
        file_hash=file_hash,
        source_file=file.filename,
        settlement_date=date.today(),
        status="PROCESSING",
    )
    try:
        db.add(batch)
        db.flush()

        errors: list[SettlementRowError] = []
        valid_records: list[SettlementRecord] = []
        total_rows = 0

        for idx, row in enumerate(reader, start=2):
            total_rows += 1
            try:
                gw_ref = (row.get("gateway_transaction_reference") or "").strip() or None
                merch_ref = (row.get("merchant_reference") or "").strip() or None
                if not gw_ref and not merch_ref:
                    raise ValueError(
                        "At least one of gateway_transaction_reference or merchant_reference is required"
                    )

                gross = _parse_non_negative_decimal(row.get("gross_amount"), "gross_amount")
                fee = _parse_non_negative_decimal(row.get("fee_amount"), "fee_amount")
                tax = _parse_non_negative_decimal(row.get("tax_amount"), "tax_amount")
                net = _parse_non_negative_decimal(row.get("net_amount"), "net_amount")

                if gross - fee - tax != net:
                    raise ValueError(
                        f"Amount mismatch: gross ({gross}) - fee ({fee}) - tax ({tax}) != net ({net})"
                    )

                currency = _parse_currency(row.get("currency"))
                settled_at = _parse_settled_at(row.get("settled_at"))

                valid_records.append(
                    SettlementRecord(
                        batch_id=batch.id,
                        gateway_transaction_reference=gw_ref,
                        merchant_reference=merch_ref,
                        gross_amount=gross,
                        fee_amount=fee,
                        tax_amount=tax,
                        net_amount=net,
                        currency=currency,
                        settled_at=settled_at,
                    )
                )
            except ValueError as exc:
                errors.append(SettlementRowError(row_number=idx, error=str(exc)))

        if total_rows == 0:
            raise SettlementValidationError("CSV contains no data rows")

        if valid_records:
            db.add_all(valid_records)
            batch.settlement_date = valid_records[0].settled_at.date()

        batch.total_rows = total_rows
        batch.valid_rows = len(valid_records)
        batch.invalid_rows = len(errors)
        batch.status = "COMPLETED" if valid_records else "FAILED"

        db.commit()
        db.refresh(batch)
        return batch, errors
    except SettlementValidationError:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise


def list_batches(
    db: Session,
    offset: int = 0,
    limit: int = 20,
) -> list[SettlementBatch]:
    safe_offset = max(offset, 0)
    safe_limit = min(max(limit, 1), 100)
    stmt = (
        select(SettlementBatch)
        .order_by(SettlementBatch.created_at.desc(), SettlementBatch.id.desc())
        .offset(safe_offset)
        .limit(safe_limit)
    )
    return list(db.execute(stmt).scalars().all())


def get_batch_by_id(
    db: Session,
    batch_id: uuid.UUID,
) -> SettlementBatch | None:
    return db.execute(
        select(SettlementBatch).where(SettlementBatch.id == batch_id)
    ).scalar_one_or_none()


def list_batch_records(
    db: Session,
    batch_id: uuid.UUID,
    offset: int = 0,
    limit: int = 50,
) -> list[SettlementRecord] | None:
    exists = db.execute(
        select(SettlementBatch.id).where(SettlementBatch.id == batch_id)
    ).scalar_one_or_none()
    if exists is None:
        return None

    safe_offset = max(offset, 0)
    safe_limit = min(max(limit, 1), 100)
    stmt = (
        select(SettlementRecord)
        .where(SettlementRecord.batch_id == batch_id)
        .order_by(SettlementRecord.created_at.asc(), SettlementRecord.id.asc())
        .offset(safe_offset)
        .limit(safe_limit)
    )
    return list(db.execute(stmt).scalars().all())
