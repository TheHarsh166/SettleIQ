import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

ExceptionSeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
ExceptionStatus = Literal["OPEN", "INVESTIGATING", "RESOLVED", "DISMISSED"]


class ExceptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exception_type: str
    severity: str
    status: str
    description: str
    created_at: datetime
    resolved_at: datetime | None


class ExceptionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ExceptionStatus | None = None
    severity: ExceptionSeverity | None = None
    notes: str | None = None


class ExceptionHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exception_id: uuid.UUID
    old_status: str | None
    new_status: str
    old_severity: str | None
    new_severity: str | None
    changed_by: str
    notes: str | None
    created_at: datetime


class ExceptionOccurrenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exception_id: uuid.UUID
    reconciliation_result_id: uuid.UUID
    detected_at: datetime
