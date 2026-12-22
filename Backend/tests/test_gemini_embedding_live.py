import math
import os

import pytest

from app.core.config import settings
from app.services.embedding_service import embed_query, embed_texts

RUN_LIVE = os.getenv("RUN_LIVE_GEMINI_TESTS", "").strip() == "1"


@pytest.mark.skipif(
    not RUN_LIVE,
    reason="Live Gemini embedding test is opt-in (set RUN_LIVE_GEMINI_TESTS=1).",
)
def test_live_gemini_embedding_generation_768_dimensions():
    assert settings.EMBEDDING_MODEL == "gemini-embedding-001"
    assert settings.EMBEDDING_DIMENSION == 768
    assert bool(settings.GEMINI_API_KEY), "GEMINI_API_KEY must be configured"

    sample_paragraph = (
        "Captured domestic UPI and domestic card transactions settle on a T+1 "
        "business day cycle when captured before 20:00 IST."
    )
    sample_question = "What is the settlement cycle for domestic UPI before 20:00 IST?"

    doc_vectors = embed_texts([sample_paragraph])
    assert len(doc_vectors) == 1
    doc_vec = doc_vectors[0]
    assert len(doc_vec) == 768
    assert all(isinstance(v, (int, float)) and math.isfinite(v) for v in doc_vec)

    query_vec = embed_query(sample_question)
    assert len(query_vec) == 768
    assert all(isinstance(v, (int, float)) and math.isfinite(v) for v in query_vec)
