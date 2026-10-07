"""Maruti FabriScan - API Tests for Inspection Ingestion and Management.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3: POST /api/v1/inspections/record.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_record_inspection_srs_contract(client: AsyncClient, seed_data):
    """Verifies that the inspection ingestion endpoint conforms exactly to SRS Section 5.3."""
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "scratches",
                "confidence": 0.9412,
                "surface_area_mm2": 14.82,
                "severity": "CRITICAL",
                "bbox_normalized": [0.32, 0.45, 0.12, 0.08]
            }
        ],
        "rejection_actuated": True,
        "frame_timestamp": "2026-09-27T22:15:30.124Z"
    }

    response = await client.post("/api/v1/inspections/record", json=payload)
    assert response.status_code == 201

    data = response.json()
    assert data["status"] == "LOGGED"
    assert "audit_uuid" in data
    assert "batch_current_ftr" in data
    assert "line_action" in data
    # 1 part inspected, 1 rejected -> 0.00% FTR
    assert data["batch_current_ftr"] == 0.0
    assert data["line_action"] == "REJECT_PNEUMATIC_DISPATCH"


@pytest.mark.asyncio
async def test_record_clean_inspection(client: AsyncClient, seed_data):
    """Inspection with no defects must record successfully with FTR 100%."""
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 1.1,
        "defects_detected": [],
        "rejection_actuated": False,
        "frame_timestamp": "2026-09-27T22:16:00.000Z"
    }

    response = await client.post("/api/v1/inspections/record", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "LOGGED"
    assert data["batch_current_ftr"] == 100.0
    assert data["line_action"] == "HOLD_REVERT_READY"


@pytest.mark.asyncio
async def test_record_inspection_validation_invalid_defect_class(client: AsyncClient, seed_data):
    """Unsupported defect class must be rejected with 422 Unprocessable Entity."""
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "unsupported_defect_name",
                "confidence": 0.90,
                "surface_area_mm2": 5.0,
                "severity": "MAJOR",
                "bbox_normalized": [0.1, 0.1, 0.2, 0.2]
            }
        ],
        "rejection_actuated": False,
        "frame_timestamp": "2026-09-27T22:15:30.124Z"
    }

    response = await client.post("/api/v1/inspections/record", json=payload)
    assert response.status_code == 422
    assert "error" in response.json()
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


@pytest.mark.asyncio
async def test_record_inspection_validation_invalid_confidence(client: AsyncClient, seed_data):
    """Confidence out of range [0.0, 1.0] must be rejected with 422."""
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "scratches",
                "confidence": 1.45,  # Invalid
                "surface_area_mm2": 5.0,
                "severity": "MAJOR",
                "bbox_normalized": [0.1, 0.1, 0.2, 0.2]
            }
        ],
        "rejection_actuated": False,
        "frame_timestamp": "2026-09-27T22:15:30.124Z"
    }

    response = await client.post("/api/v1/inspections/record", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_record_inspection_idempotency(client: AsyncClient, seed_data):
    """Submitting the same inspection_id twice returns the recorded status without double counting."""
    fixed_uuid = "a1b2c3d4-e5f6-4a5b-8c9d-0e1f2a3b4c5d"
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [],
        "rejection_actuated": False,
        "frame_timestamp": "2026-09-27T22:15:30.124Z",
        "inspection_id": fixed_uuid
    }

    # 1. First Submission
    res1 = await client.post("/api/v1/inspections/record", json=payload)
    assert res1.status_code == 201

    # 2. Second Submission (network retry simulation)
    res2 = await client.post("/api/v1/inspections/record", json=payload)
    assert res2.status_code == 201
    assert res2.json()["status"] == "LOGGED"

    # Verify batch inspected counter is only 1, not 2
    metrics_res = await client.get("/api/v1/batches/BATCH-STEEL-TATA-9941A/metrics")
    assert metrics_res.status_code == 200
    assert metrics_res.json()["total_inspected"] == 1


@pytest.mark.asyncio
async def test_query_inspections_and_detail(client: AsyncClient, seed_data):
    """Verifies listing and single-inspection query endpoints."""
    # Record one inspection
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "inclusion",
                "confidence": 0.91,
                "surface_area_mm2": 2.5,
                "severity": "MAJOR",
                "bbox_normalized": [0.2, 0.2, 0.1, 0.1]
            }
        ],
        "rejection_actuated": False,
        "frame_timestamp": "2026-09-27T22:15:30.124Z"
    }
    rec_res = await client.post("/api/v1/inspections/record", json=payload)
    assert rec_res.status_code == 201

    # List inspections
    list_res = await client.get("/api/v1/inspections?batch_id=BATCH-STEEL-TATA-9941A")
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1

    insp_id = data["items"][0]["inspection_id"]
    detail_res = await client.get(f"/api/v1/inspections/{insp_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["total_defects_count"] == 1
    assert len(detail_res.json()["defects"]) == 1


@pytest.mark.asyncio
async def test_supervisor_override(client: AsyncClient, seed_data, auth_headers):
    """Verifies that a Plant Supervisor can manually override a false reject."""
    fixed_uuid = "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "scratches",
                "confidence": 0.95,
                "surface_area_mm2": 12.0,
                "severity": "CRITICAL",
                "bbox_normalized": [0.1, 0.1, 0.1, 0.1]
            }
        ],
        "rejection_actuated": True,
        "frame_timestamp": "2026-09-27T22:15:30.124Z",
        "inspection_id": fixed_uuid
    }
    await client.post("/api/v1/inspections/record", json=payload)

    # Supervisor override to PASS
    override_payload = {
        "reason": "False reject caused by oil drop reflection verified under playback scrubber",
        "override_decision": "PASS"
    }
    ov_res = await client.post(
        f"/api/v1/inspections/{fixed_uuid}/override",
        json=override_payload,
        headers=auth_headers["supervisor"]
    )
    assert ov_res.status_code == 200
    assert ov_res.json()["rejection_actuated"] is False
