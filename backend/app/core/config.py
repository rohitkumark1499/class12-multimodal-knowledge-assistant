
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Application
    app_name: str = "Class 12 Multimodal Knowledge Assistant"
    app_env: str = "development"

    # LLM Provider
    llm_provider: str = "groq"

    # Groq
    groq_api_key: str | None = None
    groq_model: str = "qwen/qwen3.8-27b"

    # Gemini fallback configuration
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-helium"

    # LLM generation
    llm_temperature: float = 0.2
    llm_max_completion_tokens: int = 2048

    # PostgreSQL
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "postgres"
    db_password: str
    db_name: str = "class12_knowledge_assistant"
    db_schema: str = "cka"

    # JWT Authentication
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Document Chunking
    chunk_size_tokens: int = 450
    chunk_overlap_tokens: int = 75
    tokenizer_name: str = "cl100k_base"

    # Embedding
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_batch_size: int = 8

    # Retrieval
    retrieval_top_k: int = 5

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
