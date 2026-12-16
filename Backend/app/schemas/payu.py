import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PayUInitiateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    firstname: str = Field(min_length=1, max_length=60)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    productinfo: str = Field(default="SettleIQ Payment", min_length=1, max_length=100)


class PayUCheckoutParams(BaseModel):
    key: str
    txnid: str
    amount: str
    productinfo: str
    firstname: str
    email: str
    phone: str
    surl: str
    furl: str
    hash: str


class PayUInitiateResponse(BaseModel):
    payment_id: uuid.UUID
    attempt_id: uuid.UUID
    checkout_url: str
    params: PayUCheckoutParams
