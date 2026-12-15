import pytest

from app.core.config import settings
from app.schemas.auth import LoginRequest
from app.services.authentication_service import AuthenticationService


@pytest.mark.asyncio
async def test_demo_accounts_authenticate_in_production_when_enabled(db_session, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "ENABLE_DEMO_ACCOUNTS", True)
    service = AuthenticationService(db_session)

    await service.seed_default_users()

    credentials = [
        ("inspector", "Insp@12345", "LINE_QC_INSPECTOR"),
        ("supervisor", "Super@12345", "PLANT_QA_SUPERVISOR"),
        ("tata_qa", "Tata@12345", "SUPPLIER_QA"),
        ("admin", "Admin@12345", "SYSTEM_ADMINISTRATOR"),
    ]

    for username, password, role in credentials:
        token_response = await service.authenticate(LoginRequest(username=username, password=password))
        assert token_response.user.username == username
        assert token_response.user.role == role
        assert token_response.access_token
