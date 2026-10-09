"""Maruti FabriScan - Unit Tests for Security and Authentication.
Specification: MSIL-FS-SRS-2026-V1.0 Section 6.3 (NFR-SEC-02).
"""

import pytest
from datetime import timedelta
from fastapi import HTTPException
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    AuthenticatedUser
)
from app.core.constants import UserRole


def test_argon2id_password_hashing():
    """Verifies that Argon2id generates valid hashes and verifies correctly."""
    plain = "IndustrialSafe@2026"
    hashed = hash_password(plain)

    assert hashed != plain
    assert "$argon2id$" in hashed
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_generation_and_decoding():
    """Verifies JWT issuance and claim recovery."""
    token = create_access_token(
        user_id="e7b1c4a0-5cb2-4f8e-9d21-43210abced4f",
        username="supervisor_manesar",
        role=UserRole.PLANT_QA_SUPERVISOR.value,
        station_scope="STATION-MANESAR-PS04"
    )

    payload = decode_access_token(token)
    assert payload["sub"] == "e7b1c4a0-5cb2-4f8e-9d21-43210abced4f"
    assert payload["username"] == "supervisor_manesar"
    assert payload["role"] == UserRole.PLANT_QA_SUPERVISOR.value
    assert payload["station_scope"] == "STATION-MANESAR-PS04"


def test_jwt_expired_token():
    """Expired tokens must be rejected with 401."""
    expired_token = create_access_token(
        user_id="user-123",
        username="test",
        role=UserRole.LINE_QC_INSPECTOR.value,
        expires_delta=timedelta(seconds=-10)
    )

    with pytest.raises(HTTPException) as exc_info:
        decode_access_token(expired_token)
    assert exc_info.value.status_code == 401


def test_authenticated_user_role_helper():
    user = AuthenticatedUser({
        "sub": "user-1",
        "username": "super",
        "role": UserRole.PLANT_QA_SUPERVISOR.value
    })
    assert user.has_role(UserRole.PLANT_QA_SUPERVISOR) is True
    assert user.has_role(UserRole.SYSTEM_ADMINISTRATOR) is False

    admin = AuthenticatedUser({
        "sub": "admin-1",
        "username": "admin",
        "role": UserRole.SYSTEM_ADMINISTRATOR.value
    })
    # Admin bypass
    assert admin.has_role(UserRole.PLANT_QA_SUPERVISOR) is True
    assert admin.has_role(UserRole.LINE_QC_INSPECTOR) is True
