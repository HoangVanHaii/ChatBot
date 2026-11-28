"""Application Configuration Module

Uses Pydantic Settings v2 to load, validate, and manage environment variables.
Supports Google Gemini, LangSmith tracing, MinIO, PostgreSQL, FAISS, and JWT.
"""

from functools import lru_cache
import os
from pathlib import Path
from typing import List
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root path (3 levels up from this file: app/core/config.py -> root)
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent


class Settings(BaseSettings):
    """Core application settings model loaded from environment or .env file."""

    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # --------------------------------------------------------------------------
    # APPLICATION
    # --------------------------------------------------------------------------
    APP_NAME: str = Field(default="AI_Customer_Support", description="Tên ứng dụng")
    APP_ENV: str = Field(default="development", description="Môi trường triển khai")
    DEBUG: bool = Field(default=True, description="Chế độ debug")
    BACKEND_HOST: str = Field(default="0.0.0.0", description="Host lắng nghe")
    BACKEND_PORT: int = Field(default=8000, description="Port backend")

    # --------------------------------------------------------------------------
    # POSTGRESQL (ASYNCPG)
    # --------------------------------------------------------------------------
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres_password@localhost:5432/ai_customer_support",
        description="Async PostgreSQL connection string",
    )

    # --------------------------------------------------------------------------
    # GOOGLE GEMINI API
    # --------------------------------------------------------------------------
    GOOGLE_API_KEY: str = Field(default="dummy-gemini-key", description="Google Gemini API Key")
    GEMINI_CHAT_MODEL: str = Field(default="gemini-2.5-flash", description="Gemini Chat Model")
    GEMINI_EMBEDDING_MODEL: str = Field(
        default="gemini-embedding-001", description="Gemini Embedding Model"
    )

    # --------------------------------------------------------------------------
    # LANGSMITH OBSERVABILITY
    # --------------------------------------------------------------------------
    LANGCHAIN_TRACING_V2: str = Field(default="true", description="Enable LangChain tracing")
    LANGCHAIN_ENDPOINT: str = Field(
        default="https://api.smith.langchain.com", description="LangSmith API Endpoint"
    )
    LANGCHAIN_API_KEY: str = Field(default="", description="LangSmith API Key")
    LANGCHAIN_PROJECT: str = Field(default="jobmatch-vn", description="LangSmith Project Name")
    LANGCHAIN_VERBOSE: str = Field(default="false", description="LangChain verbose mode")

    # --------------------------------------------------------------------------
    # MINIO OBJECT STORAGE
    # --------------------------------------------------------------------------
    MINIO_ENDPOINT: str = Field(default="localhost:9000", description="MinIO endpoint host:port")
    MINIO_ACCESS_KEY: str = Field(default="minioadmin", description="MinIO Access Key")
    MINIO_SECRET_KEY: str = Field(default="minioadmin123", description="MinIO Secret Key")
    MINIO_BUCKET_NAME: str = Field(default="customer-documents", description="Default bucket")
    MINIO_SECURE: bool = Field(default=False, description="Use SSL/TLS for MinIO")
    MINIO_REGION: str = Field(default="us-east-1", description="MinIO Region")

    # --------------------------------------------------------------------------
    # JWT & SECURITY
    # --------------------------------------------------------------------------
    JWT_SECRET_KEY: str = Field(
        default="dev_secret_key_needs_to_be_replaced_in_production_32bytes_minimum",
        description="JWT HMAC Secret Key",
    )
    JWT_ALGORITHM: str = Field(default="HS256", description="JWT Signing Algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, description="Token TTL in minutes")

    # --------------------------------------------------------------------------
    # RAG PIPELINE
    # --------------------------------------------------------------------------
    CHUNK_SIZE: int = Field(default=500, description="Chunk size in characters/tokens")
    CHUNK_OVERLAP: int = Field(default=80, description="Chunk overlap")
    TOP_K: int = Field(default=5, description="Number of top chunks retrieved")
    SIMILARITY_THRESHOLD: float = Field(
        default=0.65, description="Minimum similarity score to accept context"
    )

    # --------------------------------------------------------------------------
    # FAISS VECTOR STORE
    # --------------------------------------------------------------------------
    FAISS_INDEX_PATH: str = Field(
        default="storage/faiss", description="Local disk path to persist FAISS index"
    )

    # --------------------------------------------------------------------------
    # FILE UPLOAD CONSTRAINTS
    # --------------------------------------------------------------------------
    MAX_UPLOAD_SIZE_MB: int = Field(default=20, description="Max upload size in MB")
    ALLOWED_EXTENSIONS: str = Field(
        default="pdf,docx,txt", description="Comma-separated allowed extensions"
    )

    # --------------------------------------------------------------------------
    # CORS
    # --------------------------------------------------------------------------
    CORS_ORIGINS: List[str] = [
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:3000",
        "http://localhost:8000",
        "*",
    ]

    @property
    def allowed_extensions_list(self) -> List[str]:
        """Return allowed extensions as a lowercase set/list."""
        return [ext.strip().lower() for ext in self.ALLOWED_EXTENSIONS.split(",") if ext.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        """Return max upload size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def configure_environment_variables(self) -> None:
        """Đồng bộ các biến môi trường vào os.environ để các thư viện như

        LangChain, LangSmith và Google Gemini tự động nhận diện.
        """
        # Google Gemini
        if self.GOOGLE_API_KEY:
            os.environ["GOOGLE_API_KEY"] = self.GOOGLE_API_KEY

        # LangSmith / LangChain tracing (chỉ bật khi có API key hợp lệ)
        if self.LANGCHAIN_API_KEY and self.LANGCHAIN_API_KEY not in ("YOUR_LANGSMITH_API_KEY", ""):
            os.environ["LANGCHAIN_TRACING_V2"] = str(self.LANGCHAIN_TRACING_V2).lower()
            os.environ["LANGCHAIN_ENDPOINT"] = self.LANGCHAIN_ENDPOINT
            os.environ["LANGCHAIN_API_KEY"] = self.LANGCHAIN_API_KEY
            os.environ["LANGCHAIN_PROJECT"] = self.LANGCHAIN_PROJECT
            # Support modern LANGSMITH_ prefix
            os.environ["LANGSMITH_TRACING"] = str(self.LANGCHAIN_TRACING_V2).lower()
            os.environ["LANGSMITH_ENDPOINT"] = self.LANGCHAIN_ENDPOINT
            os.environ["LANGSMITH_API_KEY"] = self.LANGCHAIN_API_KEY
            os.environ["LANGSMITH_PROJECT"] = self.LANGCHAIN_PROJECT
        else:
            os.environ["LANGCHAIN_TRACING_V2"] = "false"
            os.environ["LANGSMITH_TRACING"] = "false"
        os.environ["LANGCHAIN_VERBOSE"] = str(self.LANGCHAIN_VERBOSE).lower()


@lru_cache()
def get_settings() -> Settings:
    """Trả về Singleton Settings instance."""
    settings = Settings()
    settings.configure_environment_variables()
    return settings

