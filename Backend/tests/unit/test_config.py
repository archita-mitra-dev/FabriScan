from app.core.config import Settings


def test_cors_origins_accept_comma_separated_environment_value():
    settings = Settings(
        _env_file=None,
        CORS_ORIGINS="http://localhost:3000, http://localhost:5173",
    )

    assert settings.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:5173"]


def test_cors_origins_accept_json_array_environment_value():
    settings = Settings(
        _env_file=None,
        CORS_ORIGINS='["http://localhost:3000", "http://localhost:5173"]',
    )

    assert settings.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:5173"]


def test_blank_cors_origins_use_local_development_defaults():
    settings = Settings(_env_file=None, CORS_ORIGINS="")

    assert settings.CORS_ORIGINS == [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]


def test_neon_urls_are_normalized_for_async_app_and_sync_migrations():
    settings = Settings(
        _env_file=None,
        DATABASE_URL=(
            "postgresql://role:secret@ep-example-pooler.region.aws.neon.tech/neondb"
            "?sslmode=require&channel_binding=require"
        ),
        DATABASE_SYNC_URL=(
            "postgresql://role:secret@ep-example.region.aws.neon.tech/neondb"
            "?sslmode=require"
        ),
    )

    assert settings.DATABASE_URL == (
        "postgresql+asyncpg://role:secret@ep-example-pooler.region.aws.neon.tech/neondb"
        "?ssl=require"
    )
    assert settings.DATABASE_SYNC_URL == (
        "postgresql+psycopg://role:secret@ep-example.region.aws.neon.tech/neondb"
        "?sslmode=require"
    )
