"""Maruti FabriScan - API Tests for Inspection Ingestion and Management.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3: POST /api/v1/inspections/record.
"""

import base64
import hashlib
import io
import json
from uuid import UUID
import pytest
from httpx import AsyncClient
from PIL import Image as PILImage
from sqlalchemy import select
from app.models.audit import AuditEvent
from app.models.evidence import InspectionEvidence
from app.models.inspection import InspectionLog
from app.actuator.state_machine import actuator_coordinator


@pytest.mark.asyncio
async def test_inspection_requires_confirmed_line_safety_heartbeat(client, seed_data, db_session, auth_headers):
    """The interlock blocks an unconfirmed line and accepts it after an inspector heartbeat."""
    seed_data["line"].runtime_status = "LINE_INTERRUPT_WARNING"
    seed_data["line"].safety_reason = "STARTUP_UNCONFIRMED"
    seed_data["line"].safety_updated_at = None
    await db_session.flush()

    payload = {
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "conveyor_speed_mps": 0.85,
        "defects_detected": [],
        "rejection_actuated": False,
        "frame_timestamp": "2026-09-27T22:16:00.000Z",
    }

    blocked = await client.post("/api/v1/inspections/record", json=payload)
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "LINE_SAFETY_INTERLOCKED"

    heartbeat = await client.post(
        "/api/v1/system/line-state",
        headers=auth_headers["inspector"],
        json={"line_id": "LINE_04", "status": "RUNNING", "reason": "CAMERA_HEALTHY"},
    )
    assert heartbeat.status_code == 200
    assert heartbeat.json()["acknowledged"] is True

    accepted = await client.post("/api/v1/inspections/record", json=payload)
    assert accepted.status_code == 201


@pytest.mark.asyncio
async def test_record_inspection_srs_contract(client: AsyncClient, seed_data, db_session):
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
    row = await db_session.scalar(select(InspectionLog).where(InspectionLog.panel_serial_id.is_(None)))
    assert row is not None
    assert row.rejection_decision is True
    assert row.rejection_actuated is False  # mock acknowledgment is not physical confirmation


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
async def test_archive_replay_never_triggers_actuator(client: AsyncClient, seed_data, db_session):
    """A delayed local outbox replay archives the verdict without a late pulse."""
    inspection_id = "ac0f24d3-64d0-4c9e-95f9-1914559fbf45"
    gateway = actuator_coordinator.gateway
    commands_before = len(gateway.command_history)
    payload = {
        "inspection_id": inspection_id,
        "station_id": "STATION-MANESAR-PS04",
        "batch_id": "BATCH-STEEL-TATA-9941A",
        "panel_serial_id": "OFFLINE-ARCHIVE-01",
        "conveyor_speed_mps": 0.0,
        "defects_detected": [{
            "defect_class": "scratches",
            "confidence": 0.97,
            "surface_area_mm2": 15.0,
            "severity": "CRITICAL",
            "bbox_normalized": [0.1, 0.1, 0.2, 0.2],
        }],
        "rejection_actuated": False,
        "frame_timestamp": "2026-12-10T00:00:00Z",
    }
    response = await client.post("/api/v1/inspections/archive", json=payload)
    assert response.status_code == 201
    assert len(gateway.command_history) == commands_before
    row = await db_session.scalar(
        select(InspectionLog).where(InspectionLog.inspection_id == UUID(inspection_id))
    )
    assert row is not None
    assert row.rejection_actuated is False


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
async def test_panel_evidence_is_audited_and_retrievable(client: AsyncClient, seed_data, db_session):
    def encode_image(image_format):
        image = PILImage.new('RGB', (4, 3), color='white')
        output = io.BytesIO()
        image.save(output, format=image_format)
        return output.getvalue()

    frame = encode_image('JPEG')
    mask = encode_image('PNG')
    inspection_id = '83c6d620-ed87-410f-9994-c9d57c0c3410'
    payload = {
        'inspection_id': inspection_id,
        'panel_serial_id': 'MF-2026-10-00100',
        'station_id': 'STATION-MANESAR-PS04',
        'batch_id': 'BATCH-STEEL-TATA-9941A',
        'conveyor_speed_mps': 0.85,
        'defects_detected': [{
            'defect_class': 'scratches', 'confidence': 0.95,
            'surface_area_mm2': 12.0, 'severity': 'CRITICAL',
            'bbox_normalized': [0.1, 0.1, 0.1, 0.1]
        }],
        'rejection_actuated': False,
        'frame_timestamp': '2026-09-27T22:15:30.124Z',
        'frame_jpeg_base64': base64.b64encode(frame).decode(),
        'mask_png_base64': base64.b64encode(mask).decode(),
    }
    response = await client.post('/api/v1/inspections/record', json=payload)
    assert response.status_code == 201, response.text
    detail = await client.get(f'/api/v1/inspections/{inspection_id}')
    assert detail.json()['panel_serial_id'] == payload['panel_serial_id']
    for kind, content in [('frame', frame), ('mask', mask)]:
        image_response = await client.get(f'/api/v1/inspections/{inspection_id}/evidence/{kind}')
        assert image_response.status_code == 200
        assert image_response.content == content
        assert image_response.headers['X-Content-SHA256'] == hashlib.sha256(content).hexdigest()

    stored = await db_session.get(InspectionEvidence, UUID(inspection_id))
    assert stored.frame_sha256 == hashlib.sha256(frame).hexdigest()
    assert stored.mask_sha256 == hashlib.sha256(mask).hexdigest()
    audit = (await db_session.execute(select(AuditEvent).where(AuditEvent.resource_id == inspection_id))).scalars().first()
    assert audit is not None
    audited = json.loads(audit.payload_canonical_json)
    assert audited['panel_serial_id'] == payload['panel_serial_id']
    assert audited['frame_sha256'] == stored.frame_sha256
    assert audited['mask_sha256'] == stored.mask_sha256
    retry = await client.post('/api/v1/inspections/record', json=payload)
    assert retry.status_code == 201
    count = (await client.get('/api/v1/batches/BATCH-STEEL-TATA-9941A/metrics')).json()
    assert count['total_inspected'] == 1
@pytest.mark.asyncio
async def test_incomplete_evidence_is_rejected(client: AsyncClient, seed_data):
    payload = {
        'station_id': 'STATION-MANESAR-PS04',
        'batch_id': 'BATCH-STEEL-TATA-9941A',
        'conveyor_speed_mps': 0,
        'defects_detected': [],
        'rejection_actuated': False,
        'frame_timestamp': '2026-09-27T22:15:30.124Z',
        'frame_jpeg_base64': base64.b64encode(b'\xff\xd8\xffpayload').decode(),
    }
    response = await client.post('/api/v1/inspections/record', json=payload)
    assert response.status_code == 422
    assert response.json()['error']['code'] == 'INVALID_EVIDENCE'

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
