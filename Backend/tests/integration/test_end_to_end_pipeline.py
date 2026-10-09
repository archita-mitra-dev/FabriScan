"""Maruti FabriScan - Complete End-to-End Industrial Pipeline Integration Test.
Tests the entire loop: AI Result -> Backend -> Database -> Quality -> Actuator -> Audit -> NCR PDF.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from app.models.audit import AuditEvent
from app.models.rejection import VendorDebitNote
from app.actuator.state_machine import actuator_coordinator


@pytest.mark.asyncio
async def test_complete_industrial_e2e_pipeline(client: AsyncClient, seed_data, db_session):
    """Executes a full shift production cycle with anomaly detection, pneumatic actuation,
    statistical yield tracking, automated debit-note generation, and cryptographic audit.
    """
    batch_id = "BATCH-STEEL-TATA-9941A"

    # Step 1: Clean pass inspection
    clean_res = await client.post("/api/v1/inspections/record", json={
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": batch_id,
        "conveyor_speed_mps": 0.85,
        "defects_detected": [],
        "rejection_actuated": False,
        "frame_timestamp": "2026-09-27T22:15:00.000Z"
    })
    assert clean_res.status_code == 201
    assert clean_res.json()["batch_current_ftr"] == 100.00
    assert clean_res.json()["line_action"] == "HOLD_REVERT_READY"

    # Step 2: Critical defect inspection pass (simulating edge AI detection)
    defect_res = await client.post("/api/v1/inspections/record", json={
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": batch_id,
        "conveyor_speed_mps": 0.85,
        "defects_detected": [
            {
                "defect_class": "crazing",
                "confidence": 0.965,
                "surface_area_mm2": 2.15,
                "severity": "CRITICAL",
                "bbox_normalized": [0.25, 0.30, 0.15, 0.10]
            }
        ],
        "rejection_actuated": True,
        "frame_timestamp": "2026-09-27T22:15:10.000Z"
    })
    assert defect_res.status_code == 201
    # 2 parts inspected, 1 rejected -> 50.00% FTR
    assert defect_res.json()["batch_current_ftr"] == 50.00
    assert defect_res.json()["line_action"] == "REJECT_PNEUMATIC_DISPATCH"

    # Step 3: Verify hardware actuator command was executed
    assert len(actuator_coordinator.gateway.command_history) >= 1
    last_actuator_cmd = actuator_coordinator.gateway.command_history[-1]
    assert last_actuator_cmd["command"] == "TRIGGER_PNEUMATIC_EJECTOR"
    assert last_actuator_cmd["duration_ms"] == 250
    assert last_actuator_cmd["acknowledged"] is True

    # Step 4: Verify Batch SPC Metrics (PPM is now 500,000 > 50 PPM)
    metrics_res = await client.get(f"/api/v1/batches/{batch_id}/metrics")
    assert metrics_res.status_code == 200
    metrics_data = metrics_res.json()
    assert metrics_data["total_inspected"] == 2
    assert metrics_data["total_rejected"] == 1
    assert metrics_data["ppm"] == 500_000.00
    assert metrics_data["is_non_conforming"] is True
    assert metrics_data["debit_note_id"] is not None

    # Step 5: Verify Automated Vendor Debit Note was created in database
    dn_stmt = select(VendorDebitNote).where(VendorDebitNote.batch_id == batch_id)
    debit_note = (await db_session.execute(dn_stmt)).scalar_one_or_none()
    assert debit_note is not None
    assert debit_note.supplier_code == "TATA_STEEL_BOKARO"
    assert debit_note.total_rejected == 1
    assert debit_note.penalty_amount > 5000.0  # Base penalty + defect charge
    assert len(debit_note.sha256_hash) == 64

    # Step 6: Verify Non-Conformance Report PDF is downloadable
    pdf_res = await client.get(f"/api/v1/reports/non-conformance/{batch_id}")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["Content-Type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")
    assert len(pdf_res.content) > 1000

    # Step 7: Verify Cryptographic Audit Trail (Audit Logs recorded with SHA-256)
    audit_stmt = select(AuditEvent).where(AuditEvent.batch_id == batch_id).order_by(AuditEvent.timestamp.asc())
    audit_events = list((await db_session.execute(audit_stmt)).scalars().all())
    assert len(audit_events) >= 3  # Clean inspection, Critical inspection, Actuator trigger, Debit note

    for event in audit_events:
        assert len(event.sha256_hash) == 64
        assert event.payload_canonical_json is not None
