import hashlib
import re
from dataclasses import dataclass

import fitz  # PyMuPDF
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.policy import PaymentPolicy, PolicyChunk
from app.services.embedding_service import EmbeddingError, embed_texts


class PolicyIngestionError(Exception):
    """Base exception for policy ingestion errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class DuplicatePolicyError(PolicyIngestionError):
    """Raised when an identical policy PDF has already been ingested."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=409)


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    page_number: int
    text: str


@dataclass(frozen=True)
class IngestionResult:
    policy: PaymentPolicy
    chunks_created: int


def _clean_text(raw_text: str) -> str:
    """Normalize whitespace while preserving paragraph structure."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def validate_pdf_upload(
    filename: str | None,
    content_type: str | None,
    file_bytes: bytes,
) -> None:
    """Validate file extension, MIME type, size, and PDF magic header."""
    if not filename or not filename.lower().endswith(".pdf"):
        raise PolicyIngestionError("Only PDF files (.pdf) are supported.", status_code=400)

    if content_type and content_type not in (
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    ):
        raise PolicyIngestionError(
            f"Invalid content type '{content_type}'. Expected application/pdf.",
            status_code=400,
        )

    if not file_bytes:
        raise PolicyIngestionError("Uploaded PDF file is empty.", status_code=400)

    max_bytes = settings.MAX_POLICY_FILE_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise PolicyIngestionError(
            f"File size exceeds the maximum allowed limit of "
            f"{settings.MAX_POLICY_FILE_SIZE_MB} MB.",
            status_code=413,
        )

    if not file_bytes.lstrip().startswith(b"%PDF-"):
        raise PolicyIngestionError(
            "Invalid PDF file: missing PDF header signature.", status_code=400
        )


def extract_pages_from_pdf(file_bytes: bytes) -> tuple[int, list[PageText]]:
    """Open a PDF with PyMuPDF and extract cleaned text per page."""
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise PolicyIngestionError(
            f"Unable to open PDF file: {exc}", status_code=400
        ) from exc

    try:
        page_count = len(doc)
        if page_count == 0:
            raise PolicyIngestionError("The uploaded PDF has 0 pages.", status_code=400)

        pages: list[PageText] = []
        for idx in range(page_count):
            raw_text = doc[idx].get_text("text") or ""
            cleaned = _clean_text(raw_text)
            if cleaned:
                pages.append(PageText(page_number=idx + 1, text=cleaned))
    finally:
        doc.close()

    if not pages:
        raise PolicyIngestionError(
            "No extractable text found in the PDF. "
            "Scanned or image-only PDFs are not supported because OCR is not "
            "included in this MVP.",
            status_code=422,
        )

    return page_count, pages


def split_pages_into_chunks(
    pages: list[PageText],
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[TextChunk]:
    """Split extracted page texts into overlapping chunks while preserving page numbers."""
    size = chunk_size if chunk_size is not None else settings.POLICY_CHUNK_SIZE
    overlap = chunk_overlap if chunk_overlap is not None else settings.POLICY_CHUNK_OVERLAP

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[TextChunk] = []
    chunk_idx = 0
    for page in pages:
        splits = splitter.split_text(page.text)
        for piece in splits:
            cleaned_piece = piece.strip()
            if not cleaned_piece:
                continue
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    page_number=page.page_number,
                    text=cleaned_piece,
                )
            )
            chunk_idx += 1

    if not chunks:
        raise PolicyIngestionError(
            "PDF text could not be split into any non-empty chunks.",
            status_code=422,
        )

    return chunks


def ingest_policy_pdf(
    db: Session,
    *,
    filename: str | None,
    content_type: str | None,
    file_bytes: bytes,
    document_type: str = "GENERAL",
) -> IngestionResult:
    """Validate, extract, chunk, embed, and persist a payment policy PDF."""
    validate_pdf_upload(filename, content_type, file_bytes)

    file_hash = hashlib.sha256(file_bytes).hexdigest()
    existing = db.scalar(
        select(PaymentPolicy).where(PaymentPolicy.file_hash == file_hash)
    )
    if existing is not None:
        raise DuplicatePolicyError(
            f"A policy with identical content already exists "
            f"(id={existing.id}, name='{existing.document_name}')."
        )

    page_count, pages = extract_pages_from_pdf(file_bytes)
    chunks = split_pages_into_chunks(pages)

    policy = PaymentPolicy(
        document_name=filename or "unnamed.pdf",
        document_type=document_type.strip().upper() if document_type else "GENERAL",
        file_size_bytes=len(file_bytes),
        file_hash=file_hash,
        content_type=content_type or "application/pdf",
        page_count=page_count,
        processing_status="PROCESSING",
    )
    db.add(policy)
    db.flush()

    try:
        embeddings = embed_texts([c.text for c in chunks])
        chunk_models = [
            PolicyChunk(
                payment_policy_id=policy.id,
                chunk_text=chunk.text,
                page_number=chunk.page_number,
                chunk_index=chunk.chunk_index,
                embedding=vector,
            )
            for chunk, vector in zip(chunks, embeddings, strict=True)
        ]
        db.add_all(chunk_models)
        policy.processing_status = "COMPLETED"
        db.commit()
        db.refresh(policy)
    except EmbeddingError as exc:
        db.rollback()
        raise PolicyIngestionError(str(exc), status_code=502) from exc
    except Exception as exc:
        db.rollback()
        raise PolicyIngestionError(
            f"Failed to persist policy chunks: {exc}", status_code=500
        ) from exc

    return IngestionResult(policy=policy, chunks_created=len(chunks))
