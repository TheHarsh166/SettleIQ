import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.policy import PaymentPolicy, PolicyChunk
from app.services.embedding_service import EmbeddingError, embed_query


class PolicyRetrievalError(Exception):
    """Raised when policy semantic retrieval fails or input is invalid."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class RetrievedPolicyChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    document_type: str
    page_number: int
    chunk_index: int
    chunk_text: str
    cosine_distance: float
    similarity_score: float


def search_policy_chunks(
    db: Session,
    *,
    question: str,
    top_k: int | None = None,
    similarity_threshold: float | None = None,
) -> list[RetrievedPolicyChunk]:
    """Retrieve top-K relevant policy chunks for a user question using pgvector cosine similarity."""
    cleaned_question = (question or "").strip()
    if len(cleaned_question) < 3:
        raise PolicyRetrievalError(
            "Question must be at least 3 characters long.", status_code=400
        )

    k = top_k if top_k is not None else settings.POLICY_SEARCH_TOP_K
    if k < 1 or k > 20:
        raise PolicyRetrievalError("top_k must be between 1 and 20.", status_code=400)

    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else settings.POLICY_SEARCH_SIMILARITY_THRESHOLD
    )

    try:
        query_vector = embed_query(cleaned_question)
    except EmbeddingError as exc:
        raise PolicyRetrievalError(str(exc), status_code=502) from exc

    distance_expr = PolicyChunk.embedding.cosine_distance(query_vector).label(
        "cosine_distance"
    )
    max_distance = 1.0 - threshold

    stmt = (
        select(
            PolicyChunk.id,
            PolicyChunk.payment_policy_id,
            PaymentPolicy.document_name,
            PaymentPolicy.document_type,
            PolicyChunk.page_number,
            PolicyChunk.chunk_index,
            PolicyChunk.chunk_text,
            distance_expr,
        )
        .join(PaymentPolicy, PolicyChunk.payment_policy_id == PaymentPolicy.id)
        .where(PaymentPolicy.processing_status == "COMPLETED")
        .where(distance_expr <= max_distance)
        .order_by(distance_expr.asc())
        .limit(k)
    )

    rows = db.execute(stmt).all()
    return [
        RetrievedPolicyChunk(
            chunk_id=row.id,
            document_id=row.payment_policy_id,
            document_name=row.document_name,
            document_type=row.document_type,
            page_number=row.page_number,
            chunk_index=row.chunk_index,
            chunk_text=row.chunk_text,
            cosine_distance=float(row.cosine_distance),
            similarity_score=round(1.0 - float(row.cosine_distance), 6),
        )
        for row in rows
    ]
