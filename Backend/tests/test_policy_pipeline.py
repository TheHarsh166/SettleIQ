import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fitz
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models.policy import PaymentPolicy
from app.services.embedding_service import EmbeddingError
from app.services.policy_ingestion_service import (
    DuplicatePolicyError,
    PageText,
    PolicyIngestionError,
    extract_pages_from_pdf,
    ingest_policy_pdf,
    split_pages_into_chunks,
    validate_pdf_upload,
)
from app.services.policy_retrieval_service import (
    PolicyRetrievalError,
    search_policy_chunks,
)


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    """Create a valid in-memory PDF with one page per entry in pages_text."""
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _fake_vector(seed: float = 0.1) -> list[float]:
    return [seed] * settings.EMBEDDING_DIMENSION


# ---------------------------------------------------------------------------
# Part C: Validation, Extraction, Chunking
# ---------------------------------------------------------------------------


def test_validate_pdf_upload_invalid_extension() -> None:
    with pytest.raises(PolicyIngestionError) as exc_info:
        validate_pdf_upload("policy.txt", "text/plain", b"%PDF-1.4")
    assert exc_info.value.status_code == 400
    assert "Only PDF files" in exc_info.value.message


def test_validate_pdf_upload_empty_file() -> None:
    with pytest.raises(PolicyIngestionError) as exc_info:
        validate_pdf_upload("empty.pdf", "application/pdf", b"")
    assert exc_info.value.status_code == 400
    assert "empty" in exc_info.value.message.lower()


def test_validate_pdf_upload_oversized_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "MAX_POLICY_FILE_SIZE_MB", 1)
    oversized = b"%PDF-1.4" + b"0" * (1024 * 1024 + 10)
    with pytest.raises(PolicyIngestionError) as exc_info:
        validate_pdf_upload("big.pdf", "application/pdf", oversized)
    assert exc_info.value.status_code == 413


def test_extract_pages_preserves_page_numbers_and_cleans_whitespace() -> None:
    pdf_bytes = _make_pdf_bytes(
        [
            "Page one   has   extra   spaces.\n\n\n\nAnd   newlines.",
            "Page two covers chargeback SLA within 7 business days.",
        ]
    )
    page_count, pages = extract_pages_from_pdf(pdf_bytes)
    assert page_count == 2
    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert "Page one has extra spaces." in pages[0].text
    assert pages[1].page_number == 2
    assert "chargeback SLA" in pages[1].text


def test_extract_pages_scanned_pdf_without_text_returns_ocr_error() -> None:
    pdf_bytes = _make_pdf_bytes([""])  # 1 blank page, no extractable text
    with pytest.raises(PolicyIngestionError) as exc_info:
        extract_pages_from_pdf(pdf_bytes)
    assert exc_info.value.status_code == 422
    assert "OCR is not included" in exc_info.value.message


def test_extract_pages_corrupted_pdf() -> None:
    with pytest.raises(PolicyIngestionError) as exc_info:
        extract_pages_from_pdf(b"%PDF-corrupted-bytes")
    assert exc_info.value.status_code == 400


def test_split_pages_into_chunks_with_overlap_and_no_empty_chunks() -> None:
    long_text = " ".join(f"word{i}" for i in range(120))
    pages = [PageText(page_number=1, text=long_text), PageText(page_number=2, text="Short page two.")]
    chunks = split_pages_into_chunks(pages, chunk_size=120, chunk_overlap=30)

    assert len(chunks) >= 3
    assert all(c.text.strip() for c in chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert chunks[0].page_number == 1
    assert chunks[-1].page_number == 2


# ---------------------------------------------------------------------------
# Part C: Ingestion Service (Persistence, Duplicates, Embedding Failures)
# ---------------------------------------------------------------------------


def test_ingest_policy_pdf_success() -> None:
    pdf_bytes = _make_pdf_bytes(["Refunds must be settled within 5 business days."])
    mock_db = MagicMock()
    mock_db.scalar.return_value = None  # No duplicate

    with patch(
        "app.services.policy_ingestion_service.embed_texts",
        return_value=[_fake_vector(0.2)],
    ) as mock_embed:
        result = ingest_policy_pdf(
            mock_db,
            filename="refund_policy.pdf",
            content_type="application/pdf",
            file_bytes=pdf_bytes,
            document_type="REFUND",
        )

    assert result.chunks_created == 1
    assert result.policy.document_name == "refund_policy.pdf"
    assert result.policy.document_type == "REFUND"
    assert result.policy.processing_status == "COMPLETED"
    mock_embed.assert_called_once()
    mock_db.add.assert_called_once()
    mock_db.add_all.assert_called_once()
    mock_db.commit.assert_called_once()


def test_ingest_policy_pdf_duplicate_raises_conflict() -> None:
    pdf_bytes = _make_pdf_bytes(["Duplicate policy content."])
    mock_db = MagicMock()
    mock_db.scalar.return_value = PaymentPolicy(
        id=uuid.uuid4(),
        document_name="existing.pdf",
        document_type="GENERAL",
        file_size_bytes=len(pdf_bytes),
        file_hash="abc",
        content_type="application/pdf",
        page_count=1,
        processing_status="COMPLETED",
    )

    with pytest.raises(DuplicatePolicyError) as exc_info:
        ingest_policy_pdf(
            mock_db,
            filename="existing.pdf",
            content_type="application/pdf",
            file_bytes=pdf_bytes,
        )
    assert exc_info.value.status_code == 409


def test_ingest_policy_pdf_embedding_failure_rolls_back() -> None:
    pdf_bytes = _make_pdf_bytes(["Settlement cutoff is 18:00 IST."])
    mock_db = MagicMock()
    mock_db.scalar.return_value = None

    with patch(
        "app.services.policy_ingestion_service.embed_texts",
        side_effect=EmbeddingError("Gemini quota exceeded"),
    ):
        with pytest.raises(PolicyIngestionError) as exc_info:
            ingest_policy_pdf(
                mock_db,
                filename="settlement.pdf",
                content_type="application/pdf",
                file_bytes=pdf_bytes,
            )

    assert exc_info.value.status_code == 502
    assert "Gemini quota exceeded" in exc_info.value.message
    mock_db.rollback.assert_called_once()
    mock_db.commit.assert_not_called()


# ---------------------------------------------------------------------------
# Part E: Semantic Retrieval Service
# ---------------------------------------------------------------------------


def test_search_policy_chunks_invalid_question() -> None:
    mock_db = MagicMock()
    with pytest.raises(PolicyRetrievalError) as exc_info:
        search_policy_chunks(mock_db, question="hi")
    assert exc_info.value.status_code == 400


def test_search_policy_chunks_invalid_top_k() -> None:
    mock_db = MagicMock()
    with pytest.raises(PolicyRetrievalError) as exc_info:
        search_policy_chunks(mock_db, question="What is the refund SLA?", top_k=50)
    assert exc_info.value.status_code == 400


def test_search_policy_chunks_empty_knowledge_base() -> None:
    mock_db = MagicMock()
    mock_db.execute.return_value.all.return_value = []

    with patch(
        "app.services.policy_retrieval_service.embed_query",
        return_value=_fake_vector(0.3),
    ):
        results = search_policy_chunks(mock_db, question="What is the refund SLA?")

    assert results == []


def test_search_policy_chunks_embedding_failure() -> None:
    mock_db = MagicMock()
    with patch(
        "app.services.policy_retrieval_service.embed_query",
        side_effect=EmbeddingError("API key invalid"),
    ):
        with pytest.raises(PolicyRetrievalError) as exc_info:
            search_policy_chunks(mock_db, question="What is the refund SLA?")
    assert exc_info.value.status_code == 502


def test_search_policy_chunks_returns_ranked_results() -> None:
    mock_db = MagicMock()
    doc_id = uuid.uuid4()
    chunk_id = uuid.uuid4()
    mock_db.execute.return_value.all.return_value = [
        SimpleNamespace(
            id=chunk_id,
            payment_policy_id=doc_id,
            document_name="refund_policy.pdf",
            document_type="REFUND",
            page_number=2,
            chunk_index=1,
            chunk_text="Refunds must be settled within 5 business days.",
            cosine_distance=0.12,
        )
    ]

    with patch(
        "app.services.policy_retrieval_service.embed_query",
        return_value=_fake_vector(0.3),
    ):
        results = search_policy_chunks(
            mock_db, question="How long do refunds take?", top_k=3
        )

    assert len(results) == 1
    assert results[0].chunk_id == chunk_id
    assert results[0].document_id == doc_id
    assert results[0].page_number == 2
    assert results[0].similarity_score == pytest.approx(0.88)


# ---------------------------------------------------------------------------
# Part D & E: FastAPI Endpoint Tests
# ---------------------------------------------------------------------------


def test_policy_api_upload_and_search_endpoints() -> None:
    mock_db = MagicMock()
    mock_db.scalar.return_value = None
    policy_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    def _override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)

    try:
        pdf_bytes = _make_pdf_bytes(["Chargeback disputes require evidence within 7 days."])
        with patch(
            "app.services.policy_ingestion_service.embed_texts",
            return_value=[_fake_vector(0.1)],
        ), patch("app.api.v1.policies.ingest_policy_pdf") as mock_ingest:
            mock_ingest.return_value = SimpleNamespace(
                policy=SimpleNamespace(
                    id=policy_id,
                    document_name="chargeback.pdf",
                    document_type="DISPUTE",
                    file_size_bytes=len(pdf_bytes),
                    page_count=1,
                    processing_status="COMPLETED",
                    created_at=now,
                ),
                chunks_created=1,
            )
            resp = client.post(
                "/api/v1/policies/upload",
                files={"file": ("chargeback.pdf", pdf_bytes, "application/pdf")},
                data={"document_type": "DISPUTE"},
            )
        assert resp.status_code == 201
        body = resp.json()
        assert body["document_name"] == "chargeback.pdf"
        assert body["chunks_created"] == 1
        assert "embedding" not in body

        with patch("app.api.v1.policies.search_policy_chunks", return_value=[]):
            search_resp = client.post(
                "/api/v1/policies/search",
                json={"question": "What is the chargeback window?", "top_k": 5},
            )
        assert search_resp.status_code == 200
        assert search_resp.json()["total_results"] == 0
    finally:
        app.dependency_overrides.clear()
