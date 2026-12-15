"""Maruti FabriScan - Application Settings and Configuration.
Utilizes Pydantic Settings v2.
"""

import json
from typing import Annotated, List, Union
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


_DEFAULT_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    APP_ENV: str = Field(default="development", description="development, testing, production")
    APP_NAME: str = Field(default="Maruti FabriScan AOI Backend")
    APP_HOST: str = Field(default="0.0.0.0")
    APP_PORT: int = Field(default=8000)
    API_V1_PREFIX: str = Field(default="/api/v1")
    ENABLE_DEMO_ACCOUNTS: bool = Field(
        default=False,
        description="Seed demo logins outside development; enable only for public demos"
    )

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/fabriscan",
        description="Async SQLAlchemy database connection URI"
    )
    DATABASE_SYNC_URL: str = Field(
        default="",
        description="Synchronous database connection URI for migrations"
    )
    DB_POOL_SIZE: int = Field(default=20)
    DB_MAX_OVERFLOW: int = Field(default=10)
    DB_POOL_TIMEOUT: int = Field(default=30)
    DB_POOL_RECYCLE: int = Field(default=1800)

    # Security & Authentication
    JWT_SECRET: str = Field(
        default="msil_fabriscan_super_secret_jwt_key_2026_iatf16949_production_baseline",
        description="JWT cryptographic signing key"
    )
    JWT_ALGORITHM: str = Field(default="HS256")
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=480, description="8-hour operational shift")

    # Actuator & Industrial Control
    ACTUATOR_MODE: str = Field(default="mock", description="mock, websocket, plc")
    ACTUATOR_WS_URL: str = Field(default="ws://localhost:8000/ws/rejection-relay")
    LINE_SAFETY_LEASE_SECONDS: float = Field(default=3.5, gt=1.0, le=10.0)
    DEFAULT_REJECTION_DURATION_MS: int = Field(default=250)
    MAX_REJECTION_DURATION_MS: int = Field(default=1000)
    MIN_REJECTION_DURATION_MS: int = Field(default=50)

    # Storage Paths
    REPORT_STORAGE_PATH: str = Field(default="reports")
    EVIDENCE_STORAGE_PATH: str = Field(default="evidence")
    MODEL_REGISTRY_PATH: str = Field(default="../AI/models")

    # Quality & Business Rules
    PPM_NCR_THRESHOLD: float = Field(default=50.0, description="PPM threshold triggering automated NCR")
    BASE_DEBIT_PENALTY_INR: float = Field(default=5000.0, description="Base NCR penalty amount in INR")
    PER_DEFECT_PENALTY_INR: float = Field(default=750.0, description="Per-defective-part recovery charge in INR")

    # CORS
    CORS_ORIGINS: Annotated[List[str], NoDecode] = Field(default=_DEFAULT_CORS_ORIGINS)

    # Logging
    LOG_LEVEL: str = Field(default="INFO")

    @model_validator(mode="after")
    def normalize_database_urls(self):
        """Normalize hosted PostgreSQL URLs for asyncpg and Alembic drivers."""
        async_url = self.DATABASE_URL.strip()
        if async_url.startswith("postgres://"):
            async_url = "postgresql+asyncpg://" + async_url[len("postgres://"):]
        elif async_url.startswith("postgresql://"):
            async_url = "postgresql+asyncpg://" + async_url[len("postgresql://"):]

        sync_url = self.DATABASE_SYNC_URL.strip()
        if not sync_url:
            if async_url.startswith("postgresql+asyncpg://"):
                sync_url = "postgresql+psycopg://" + async_url[len("postgresql+asyncpg://"):]
            elif async_url.startswith("sqlite+aiosqlite:"):
                sync_url = async_url.replace("sqlite+aiosqlite:", "sqlite:", 1)
            else:
                sync_url = async_url
        elif sync_url.startswith("postgres://"):
            sync_url = "postgresql+psycopg://" + sync_url[len("postgres://"):]
        elif sync_url.startswith("postgresql://"):
            sync_url = "postgresql+psycopg://" + sync_url[len("postgresql://"):]

        # Neon supplies libpq-style sslmode=require URLs. SQLAlchemy's asyncpg
        # dialect passes URL query keys as asyncpg keyword arguments, where the
        # corresponding parameter is named ssl. channel_binding is a libpq
        # option too; asyncpg does not implement it as a connection keyword.
        if async_url.startswith("postgresql+asyncpg://"):
            parsed = urlsplit(async_url)
            query = []
            for key, value in parse_qsl(parsed.query, keep_blank_values=True):
                if key == "sslmode":
                    key = "ssl"
                elif key == "channel_binding":
                    continue
                query.append((key, value))
            async_url = urlunsplit(parsed._replace(query=urlencode(query)))

        self.DATABASE_URL = async_url
        self.DATABASE_SYNC_URL = sync_url
        return self

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            value = v.strip()
            if not value:
                return _DEFAULT_CORS_ORIGINS.copy()
            if value.startswith("["):
                try:
                    origins = json.loads(value)
                except json.JSONDecodeError as exc:
                    raise ValueError("CORS_ORIGINS must be comma-separated values or a JSON array") from exc
                if not isinstance(origins, list) or not all(
                    isinstance(origin, str) and origin.strip() for origin in origins
                ):
                    raise ValueError("CORS_ORIGINS JSON array must contain non-empty strings")
                return [origin.strip() for origin in origins]
            origins = [origin.strip() for origin in value.split(",") if origin.strip()]
            return origins or _DEFAULT_CORS_ORIGINS.copy()
        if isinstance(v, list):
            return v
        raise ValueError("CORS_ORIGINS must be a comma-separated string or a list of origins")

    @property
    def reports_dir(self) -> Path:
        p = Path(self.REPORT_STORAGE_PATH)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def evidence_dir(self) -> Path:
        p = Path(self.EVIDENCE_STORAGE_PATH)
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
