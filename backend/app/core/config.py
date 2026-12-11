from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application configuration, loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Bilim AI"
    environment: str = "development"
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173"

    # Security
    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720

    # Database
    database_url: str = "postgresql+asyncpg://rag:rag@localhost:5434/rag"

    # AI provider (any OpenAI-compatible API: OpenAI, Gemini, OpenRouter, Ollama)
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536
    embedding_batch_size: int = 64
    embedding_send_dimensions: bool = True

    # RAG
    retrieval_top_k: int = 6
    retrieval_min_similarity: float = 0.30
    max_context_chars: int = 12_000
    chunk_size: int = 900
    chunk_overlap: int = 150
    history_messages: int = 6

    # Uploads
    upload_dir: Path = BACKEND_DIR / "storage" / "uploads"
    max_upload_mb: int = 40

    # Demo seed
    seed_demo_users: bool = True
    seed_admin_email: str = "admin@bilim.uz"
    seed_admin_password: str = "Admin123!"
    seed_user_email: str = "user@bilim.uz"
    seed_user_password: str = "User123!"

    @field_validator("chunk_overlap")
    @classmethod
    def overlap_must_be_smaller_than_chunk(cls, value: int, info) -> int:
        chunk_size = info.data.get("chunk_size")
        if chunk_size is not None and value >= chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def ai_base_url(self) -> str | None:
        """Optional OpenAI-compatible endpoint (Gemini, OpenRouter, Ollama...)."""
        base_url = self.openai_base_url.strip()
        return base_url or None

    def ensure_directories(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
