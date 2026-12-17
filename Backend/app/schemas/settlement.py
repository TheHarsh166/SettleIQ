import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class SettlementRowError(BaseModel):
    row_number: int
    error: str


class SettlementRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    batch_id: uuid.UUID
    gateway_transaction_reference: str | None
    merchant_reference: str | None
    gross_amount: Decimal
    fee_amount: Decimal
    tax_amount: Decimal
    net_amount: Decimal
    currency: str
    settled_at: datetime | None
    created_at: datetime


class SettlementBatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    batch_reference: str
    file_hash: str | None
    source_file: str | None
    settlement_date: date
    received_at: datetime
    status: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    created_at: datetime


class SettlementUploadResponse(BaseModel):
    batch: SettlementBatchResponse
    errors: list[SettlementRowError]
