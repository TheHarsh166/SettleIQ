import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PolicyUploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_name: str
    document_type: str
    file_size_bytes: int
    page_count: int
    processing_status: str
    chunks_created: int
    created_at: datetime


class PolicySummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_name: str
    document_type: str
    file_size_bytes: int
    content_type: str
    page_count: int
    processing_status: str
    error_message: str | None = None
    created_at: datetime


class PolicyListResponse(BaseModel):
    items: list[PolicySummaryResponse]
    total: int


class PolicyDeleteResponse(BaseModel):
    id: uuid.UUID
    document_name: str
    deleted: bool


class PolicySearchRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)


class PolicySearchResultItem(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    document_type: str
    page_number: int
    chunk_index: int
    chunk_text: str
    cosine_distance: float
    similarity_score: float


class PolicySearchResponse(BaseModel):
    question: str
    total_results: int
    results: list[PolicySearchResultItem]


class PolicyAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)


class PolicySourceCitation(BaseModel):
    document_id: uuid.UUID
    document_name: str
    document_type: str
    page_number: int
    chunk_index: int
    similarity_score: float


class PolicyAskResponse(BaseModel):
    question: str
    answer: str
    sources: list[PolicySourceCitation]
    grounded: bool
    chunks_retrieved: int
