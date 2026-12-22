from pydantic import AnyHttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str

    PAYU_MERCHANT_KEY: str = ""
    PAYU_MERCHANT_SALT: str = ""
    PAYU_CHECKOUT_URL: AnyHttpUrl = "https://test.payu.in/_payment"
    PAYU_INFO_URL: AnyHttpUrl = "https://test.payu.in/merchant/postservice.php?form=2"
    PAYU_SUCCESS_URL: AnyHttpUrl = "http://localhost:8000/api/v1/payments/payu/success"
    PAYU_FAILURE_URL: AnyHttpUrl = "http://localhost:8000/api/v1/payments/payu/failure"

    # Gemini / Embeddings & LLM
    GEMINI_API_KEY: str = ""
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIMENSION: int = 768
    GEMINI_LLM_MODEL: str = "gemini-2.5-flash"
    GEMINI_TIMEOUT_SECONDS: int = 30
    GEMINI_MAX_OUTPUT_TOKENS: int = 512

    # Policy ingestion & chunking
    MAX_POLICY_FILE_SIZE_MB: int = 10
    POLICY_CHUNK_SIZE: int = 1000
    POLICY_CHUNK_OVERLAP: int = 200

    # Policy semantic retrieval
    POLICY_SEARCH_TOP_K: int = 5
    POLICY_SEARCH_SIMILARITY_THRESHOLD: float = 0.35

    # Investigation Agent safeguards
    INVESTIGATION_MAX_STEPS: int = 10
    INVESTIGATION_MAX_TOOL_CALLS: int = 8

    # CORS (comma-separated origins for production deployment)
    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174,http://localhost:3000"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
