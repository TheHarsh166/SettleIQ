import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class GatewayAttemptCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GatewayAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID | None
    merchant_transaction_id: str
    payu_transaction_id: str | None
    amount: Decimal
    currency: str
    status: str
    transaction_time: datetime
    created_at: datetime
