import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class RefundCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID
    gateway_transaction_id: uuid.UUID
    merchant_refund_id: str
    payu_refund_id: str | None
    amount: Decimal
    status: str
    created_at: datetime
    updated_at: datetime
