import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.policy import PaymentPolicy
from app.schemas.policy import (
    PolicyAskRequest,
    PolicyAskResponse,
    PolicyDeleteResponse,
    PolicyListResponse,
    PolicySearchRequest,
    PolicySearchResponse,
    PolicySearchResultItem,
    PolicySourceCitation,
    PolicySummaryResponse,
    PolicyUploadResponse,
)
from app.services.policy_ingestion_service import (
    PolicyIngestionError,
    ingest_policy_pdf,
)
from app.services.policy_qa_service import (
    PolicyQAError,
    answer_policy_question,
)
from app.services.policy_retrieval_service import (
    PolicyRetrievalError,
    search_policy_chunks,
)

router = APIRouter(prefix="/policies", tags=["policies"])


@router.post(
    "/upload",
    response_model=PolicyUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_policy_document(
    file: UploadFile = File(...),
    document_type: str = Form("GENERAL"),
    db: Session = Depends(get_db),
) -> PolicyUploadResponse:
    """Upload a payment policy PDF, extract text, chunk, embed, and store in pgvector."""
    file_bytes = await file.read()
    try:
        result = ingest_policy_pdf(
            db,
            filename=file.filename,
            content_type=file.content_type,
            file_bytes=file_bytes,
            document_type=document_type,
        )
    except PolicyIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return PolicyUploadResponse(
        id=result.policy.id,
        document_name=result.policy.document_name,
        document_type=result.policy.document_type,
        file_size_bytes=result.policy.file_size_bytes,
        page_count=result.policy.page_count,
        processing_status=result.policy.processing_status,
        chunks_created=result.chunks_created,
        created_at=result.policy.created_at,
    )


@router.get("", response_model=PolicyListResponse)
def list_policies(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> PolicyListResponse:
    """List uploaded payment policy documents."""
    total = db.scalar(select(func.count()).select_from(PaymentPolicy)) or 0
    policies = db.scalars(
        select(PaymentPolicy)
        .order_by(PaymentPolicy.created_at.desc())
        .offset(offset)
        .limit(min(limit, 100))
    ).all()
    return PolicyListResponse(
        items=[PolicySummaryResponse.model_validate(p) for p in policies],
        total=total,
    )


@router.get("/{policy_id}", response_model=PolicySummaryResponse)
def get_policy(
    policy_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> PolicySummaryResponse:
    """Retrieve metadata and processing status for a single policy document."""
    policy = db.get(PaymentPolicy, policy_id)
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy {policy_id} not found.",
        )
    return PolicySummaryResponse.model_validate(policy)


@router.delete("/{policy_id}", response_model=PolicyDeleteResponse)
def delete_policy(
    policy_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> PolicyDeleteResponse:
    """Delete a policy document and cascade-delete its chunks."""
    policy = db.get(PaymentPolicy, policy_id)
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy {policy_id} not found.",
        )
    doc_name = policy.document_name
    db.delete(policy)
    db.commit()
    return PolicyDeleteResponse(id=policy_id, document_name=doc_name, deleted=True)


@router.post("/search", response_model=PolicySearchResponse)
def search_policies(
    payload: PolicySearchRequest,
    db: Session = Depends(get_db),
) -> PolicySearchResponse:
    """Semantic search over ingested policy chunks using pgvector cosine similarity."""
    try:
        chunks = search_policy_chunks(
            db,
            question=payload.question,
            top_k=payload.top_k,
        )
    except PolicyRetrievalError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return PolicySearchResponse(
        question=payload.question,
        total_results=len(chunks),
        results=[
            PolicySearchResultItem(
                chunk_id=c.chunk_id,
                document_id=c.document_id,
                document_name=c.document_name,
                document_type=c.document_type,
                page_number=c.page_number,
                chunk_index=c.chunk_index,
                chunk_text=c.chunk_text,
                cosine_distance=c.cosine_distance,
                similarity_score=c.similarity_score,
            )
            for c in chunks
        ],
    )


@router.post("/ask", response_model=PolicyAskResponse)
def ask_policy_question(
    payload: PolicyAskRequest,
    db: Session = Depends(get_db),
) -> PolicyAskResponse:
    """Answer a payment policy question using retrieved chunks and Gemini."""
    try:
        result = answer_policy_question(
            db,
            question=payload.question,
            top_k=payload.top_k,
        )
    except PolicyQAError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return PolicyAskResponse(
        question=result.question,
        answer=result.answer,
        sources=[
            PolicySourceCitation(
                document_id=s.document_id,
                document_name=s.document_name,
                document_type=s.document_type,
                page_number=s.page_number,
                chunk_index=s.chunk_index,
                similarity_score=s.similarity_score,
            )
            for s in result.sources
        ],
        grounded=result.grounded,
        chunks_retrieved=result.chunks_retrieved,
    )
