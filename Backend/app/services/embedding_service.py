from google import genai
from google.genai import types

from app.core.config import settings


class EmbeddingError(Exception):
    """Raised when generating embeddings via Gemini fails."""


def _get_genai_client() -> genai.Client:
    if not settings.GEMINI_API_KEY:
        raise EmbeddingError(
            "GEMINI_API_KEY is not configured. Set it in your environment or .env file."
        )
    return genai.Client(api_key=settings.GEMINI_API_KEY)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a list of document chunks using Gemini."""
    if not texts:
        return []

    client = _get_genai_client()
    try:
        response = client.models.embed_content(
            model=settings.EMBEDDING_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(
                output_dimensionality=settings.EMBEDDING_DIMENSION,
                task_type="RETRIEVAL_DOCUMENT",
            ),
        )
    except Exception as exc:
        raise EmbeddingError(f"Gemini embedding request failed: {exc}") from exc

    if not response.embeddings or len(response.embeddings) != len(texts):
        raise EmbeddingError(
            "Gemini embedding response count did not match input text count."
        )

    vectors: list[list[float]] = []
    for item in response.embeddings:
        values = list(item.values or [])
        if len(values) != settings.EMBEDDING_DIMENSION:
            raise EmbeddingError(
                f"Expected embedding dimension {settings.EMBEDDING_DIMENSION}, "
                f"got {len(values)}."
            )
        vectors.append(values)
    return vectors


def embed_query(text: str) -> list[float]:
    """Generate an embedding for a single user search query using Gemini."""
    cleaned = text.strip()
    if not cleaned:
        raise EmbeddingError("Query text cannot be empty.")

    client = _get_genai_client()
    try:
        response = client.models.embed_content(
            model=settings.EMBEDDING_MODEL,
            contents=cleaned,
            config=types.EmbedContentConfig(
                output_dimensionality=settings.EMBEDDING_DIMENSION,
                task_type="RETRIEVAL_QUERY",
            ),
        )
    except Exception as exc:
        raise EmbeddingError(f"Gemini query embedding request failed: {exc}") from exc

    if not response.embeddings:
        raise EmbeddingError("Gemini returned no embeddings for query.")

    values = list(response.embeddings[0].values or [])
    if len(values) != settings.EMBEDDING_DIMENSION:
        raise EmbeddingError(
            f"Expected embedding dimension {settings.EMBEDDING_DIMENSION}, "
            f"got {len(values)}."
        )
    return values
