"""Maruti FabriScan - API Tests for Batch Operations and Lifecycle.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_batch(client: AsyncClient, seed_data, auth_headers):
    payload = {
        "batch_id": "BATCH-NEW-COIL-002",
        "line_id": "LINE_04",
        "supplier_code": "TATA_STEEL_BOKARO",
        "material_grade": "CR4_EXTRA_DEEP_DRAWING"
    }
    response = await client.post("/api/v1/batches", json=payload, headers=auth_headers["supervisor"])
    assert response.status_code == 201
    data = response.json()
    assert data["batch_id"] == "BATCH-NEW-COIL-002"
    assert data["status"] == "ACTIVE"


@pytest.mark.asyncio
async def test_close_batch(client: AsyncClient, seed_data, auth_headers):
    response = await client.post(
        "/api/v1/batches/BATCH-STEEL-TATA-9941A/close",
        headers=auth_headers["supervisor"]
    )
    assert response.status_code == 200
    assert response.json()["status"] == "CLOSED"
    assert response.json()["end_time"] is not None


@pytest.mark.asyncio
async def test_get_batch_metrics(client: AsyncClient, seed_data):
    response = await client.get("/api/v1/batches/BATCH-STEEL-TATA-9941A/metrics")
    assert response.status_code == 200
    data = response.json()
    assert data["batch_id"] == "BATCH-STEEL-TATA-9941A"
    assert data["ftr_percent"] == 100.0
    assert data["ppm"] == 0.0
    assert data["is_non_conforming"] is False
