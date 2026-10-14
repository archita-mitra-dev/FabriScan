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
