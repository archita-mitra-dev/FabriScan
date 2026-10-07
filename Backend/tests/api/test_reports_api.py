"""Maruti FabriScan - API Tests for PDF Report and Debit Note Generation.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3: GET /api/v1/reports/non-conformance/{batch_id}.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_download_ncr_pdf_report(client: AsyncClient, seed_data):
    """Verifies that the non-conformance endpoint streams a valid ISO/IATF 16949 ReportLab PDF."""
    # 1. Record an inspection with defect to populate batch metrics
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "crazing",
                "confidence": 0.98,
                "surface_area_mm2": 3.4,
                "severity": "CRITICAL",
                "bbox_normalized": [0.1, 0.1, 0.2, 0.2]
            }
        ],
        "rejection_actuated": True,
        "frame_timestamp": "2026-09-27T22:15:30.124Z"
    }
    await client.post("/api/v1/inspections/record", json=payload)

    # 2. Download NCR Report PDF
    response = await client.get("/api/v1/reports/non-conformance/BATCH-STEEL-TATA-9941A")
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/pdf"
    assert "attachment; filename=MSIL_NCR_BATCH-STEEL-TATA-9941A.pdf" in response.headers["Content-Disposition"]

    # PDF binary must start with the standard PDF magic signature '%PDF-'
    assert response.content.startswith(b"%PDF-")
    assert len(response.content) > 1000  # Non-empty valid document


@pytest.mark.asyncio
async def test_list_debit_notes(client: AsyncClient, seed_data, auth_headers):
    # Trigger an inspection with rejection to spawn a debit note
    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "rolled_in_scale",
                "confidence": 0.94,
                "surface_area_mm2": 18.0,
                "severity": "CRITICAL",
                "bbox_normalized": [0.2, 0.2, 0.3, 0.3]
            }
        ],
        "rejection_actuated": True,
        "frame_timestamp": "2026-09-27T22:15:30.124Z"
    }
    await client.post("/api/v1/inspections/record", json=payload)

    response = await client.get("/api/v1/reports/debit-notes", headers=auth_headers["supervisor"])
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["batch_id"] == "BATCH-STEEL-TATA-9941A"
    assert data[0]["threshold_ppm"] == 50.0
