"""Maruti FabriScan - Security & RBAC Enforcement Tests.
Specification: MSIL-FS-SRS-2026-V1.0 Section 6.3 (NFR-SEC-02).
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_unauthenticated_request_rejected(client: AsyncClient):
    """Requests to supervisor routes without credentials must receive 401 Unauthorized."""
    payload = {
        "camera_id": "CAM_01",
        "station_id": "STATION-MANESAR-PS04",
        "pixels_per_mm": 14.5,
        "change_reason": "Testing unauthorized access"
    }
    response = await client.put("/api/v1/calibration/CAM_01", json=payload)
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_inspector_cannot_modify_calibration(client: AsyncClient, seed_data, auth_headers):
    """Line QC Inspector attempting to modify spatial calibration K must receive 403 Forbidden (NFR-SEC-02)."""
    payload = {
        "camera_id": "CAM_01",
        "station_id": "STATION-MANESAR-PS04",
        "pixels_per_mm": 15.0,
        "change_reason": "Inspector trying to adjust calibration"
    }
    response = await client.put(
        "/api/v1/calibration/CAM_01",
        json=payload,
        headers=auth_headers["inspector"]
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN_INSUFFICIENT_ROLE"


@pytest.mark.asyncio
async def test_supervisor_can_modify_calibration(client: AsyncClient, seed_data, auth_headers):
    """Plant QA Supervisor is authorized to update spatial calibration K (NFR-SEC-02)."""
    payload = {
        "camera_id": "CAM_01",
        "station_id": "STATION-MANESAR-PS04",
        "pixels_per_mm": 13.85,
        "change_reason": "Quarterly optical target gauge recalibration"
    }
    response = await client.put(
        "/api/v1/calibration/CAM_01",
        json=payload,
        headers=auth_headers["supervisor"]
    )
    assert response.status_code == 200
    data = response.json()
    assert data["pixels_per_mm"] == 13.85
    assert data["version"] == 2
    assert data["status"] == "ACTIVE"


@pytest.mark.asyncio
async def test_admin_can_manage_users(client: AsyncClient, seed_data, auth_headers):
    """System Administrator can register new operational users."""
    payload = {
        "username": "new_inspector_44",
        "email": "insp44@maruti.co.in",
        "password": "Password@999",
        "full_name": "New Inspector 44",
        "role": "LINE_QC_INSPECTOR"
    }
    response = await client.post("/api/v1/users", json=payload, headers=auth_headers["admin"])
    assert response.status_code == 201
    assert response.json()["username"] == "new_inspector_44"
