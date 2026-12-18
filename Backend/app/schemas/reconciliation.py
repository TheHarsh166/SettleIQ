import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ReconciliationStatus = Literal[
    "MATCHED",
    "MISMATCHED",
    "MISSING_GATEWAY",
    "MISSING_SETTLEMENT",
    "UNKNOWN_GATEWAY",
    "UNKNOWN_SETTLEMENT",
    "DUPLICATE",
]


class PaymentInput(BaseModel):
    id: uuid.UUID
    merchant_reference: str
    amount: Decimal
    currency: str
    status: str


class GatewayTransactionInput(BaseModel):
    id: uuid.UUID
    payment_id: uuid.UUID | None = None
    merchant_transaction_id: str
    payu_transaction_id: str | None = None
    amount: Decimal
    currency: str
    status: str
    transaction_time: datetime


class SettlementRecordInput(BaseModel):
    id: uuid.UUID
    gateway_transaction_reference: str | None = None
    merchant_reference: str | None = None
    gross_amount: Decimal
    fee_amount: Decimal
    tax_amount: Decimal
    net_amount: Decimal
    currency: str
    settled_at: datetime | None = None


class RefundInput(BaseModel):
    id: uuid.UUID
    payment_id: uuid.UUID
    amount: Decimal
    status: str


class ReconciliationOutcome(BaseModel):
    result_status: ReconciliationStatus
    payment_id: uuid.UUID | None = None
    gateway_transaction_id: uuid.UUID | None = None
    settlement_record_id: uuid.UUID | None = None
    expected_amount: Decimal | None = None
    actual_amount: Decimal | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)


class ReconciliationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    started_at: datetime
    completed_at: datetime | None
    total_results: int
    matched_count: int
    exception_count: int


class ReconciliationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    payment_id: uuid.UUID | None
    gateway_transaction_id: uuid.UUID | None
    settlement_record_id: uuid.UUID | None
    result_status: str
    expected_amount: Decimal | None
    actual_amount: Decimal | None
    evidence: dict[str, Any]
    created_at: datetime
