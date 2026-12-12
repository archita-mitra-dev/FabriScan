"""Maruti FabriScan - System State & Industrial Control Endpoints.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 6.2 (NFR-REL-01), 6.3.
"""

import json
from pathlib import Path
from typing import Dict, Any
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.plant_line import PlantLine
from app.actuator.state_machine import actuator_coordinator
from app.services.model_service import ModelService
from app.services.audit_service import AuditService
from app.core.constants import LineStatus, AuditEventType
from app.core.security import require_inspector_or_above, require_supervisor, AuthenticatedUser
from app.utils.timestamps import now_utc

router = APIRouter(prefix="/system", tags=["System & Industrial Interlocks"])


class LineStateUpdate(BaseModel):
    line_id: str
    status: LineStatus
    reason: str = Field(..., description="E.g. 'CAMERA_DISCONNECTED' or 'FPS_BELOW_15'")


@router.get(
    "/status",
    summary="Get line operational status and actuator state",
    description="Returns active industrial state machine status and emergency stop flag."
)
async def get_system_status() -> Dict[str, Any]:
    return {
        "actuator_state": actuator_coordinator.current_state.value,
        "emergency_stop_active": actuator_coordinator._emergency_stop_active,
        "gateway_connected": actuator_coordinator.gateway.is_connected(),
    }


@router.post(
    "/line-state",
    summary="Update plant line operational state (Fail-Safe Trigger)",
    description="Implements NFR-REL-01: Asserts LINE_INTERRUPT_WARNING when sensor drops or FPS < 15."
)
async def update_line_state(
    payload: LineStateUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_inspector_or_above),
):
    line = await db.get(PlantLine, payload.line_id)
    if line is None:
        raise HTTPException(status_code=404, detail={"code": "LINE_NOT_FOUND", "message": "Unknown production line"})

    previous_state = (line.runtime_status, line.safety_reason)
    line.runtime_status = payload.status.value
    line.safety_reason = payload.reason[:64]
    line.safety_updated_at = now_utc()
    await db.flush()

    # Heartbeats refresh the safety lease but only state transitions create audit rows.
    if previous_state != (line.runtime_status, line.safety_reason):
        audit_service = AuditService(db)
        await audit_service.record_audit_event(
            event_type=AuditEventType.LINE_STATE_CHANGED.value,
            action="UPDATE_LINE_STATE",
            resource_type="plant_line",
            resource_id=payload.line_id,
            payload={
                "line_id": payload.line_id,
                "status": payload.status.value,
                "reason": payload.reason,
                "reported_by": current_user.username,
            }
        )
    return {
        "line_id": payload.line_id,
        "status": payload.status.value,
        "acknowledged": True,
        "safety_updated_at": line.safety_updated_at.isoformat(),
    }


@router.post(
    "/emergency-stop",
    summary="Trip Industrial Emergency Stop (Supervisor Only)",
    description="Engages hardware safety interlock; suppresses all pneumatic ejector commands."
)
async def trip_emergency_stop(
    current_user: AuthenticatedUser = Depends(require_supervisor),
    db: AsyncSession = Depends(get_db)
):
    actuator_coordinator.trigger_emergency_stop()
    audit_service = AuditService(db)
    await audit_service.record_audit_event(
        event_type=AuditEventType.ACTUATOR_FAULT.value,
        action="TRIP_EMERGENCY_STOP",
        resource_type="actuator_gateway",
        resource_id="ALL",
        payload={"triggered_by": current_user.username}
    )
    return {"emergency_stop_active": True, "state": actuator_coordinator.current_state.value}


@router.post(
    "/reset-emergency-stop",
    summary="Reset Industrial Emergency Stop (Supervisor Only)"
)
async def reset_emergency_stop(
    current_user: AuthenticatedUser = Depends(require_supervisor),
    db: AsyncSession = Depends(get_db)
):
    actuator_coordinator.reset_emergency_stop()
    audit_service = AuditService(db)
    await audit_service.record_audit_event(
        event_type=AuditEventType.ACTUATOR_COMMAND.value,
        action="RESET_EMERGENCY_STOP",
        resource_type="actuator_gateway",
        resource_id="ALL",
        payload={"reset_by": current_user.username}
    )
    return {"emergency_stop_active": False, "state": actuator_coordinator.current_state.value}


@router.get(
    "/models",
    summary="List deployed AI segmentation models",
    description="Reads metadata from AI/models registry without duplicating large binary artifacts."
)
async def list_models(db: AsyncSession = Depends(get_db)):
    model_service = ModelService(db)
    return await model_service.list_models()


@router.get(
    "/models/{model_version}/artifact",
    summary="Download a registered ONNX model artifact",
    response_class=FileResponse
)
async def get_model_artifact(model_version: str):
    model_root = ModelService.get_model_root()
    registry_path = model_root / "registry.json"
    if not registry_path.is_file():
        raise HTTPException(status_code=503, detail="AI model registry is unavailable")

    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="AI model registry could not be read") from exc

    model_info = registry.get("models", {}).get(model_version)
    if not isinstance(model_info, dict):
        raise HTTPException(status_code=404, detail="Registered model version not found")

    package_name = Path(model_info.get("packagePath", model_version)).name
    package_dir = (model_root / package_name).resolve()
    if not package_dir.is_relative_to(model_root):
        raise HTTPException(status_code=404, detail="Registered model package not found")

    model_path = (package_dir / model_info.get("modelFile", "model.onnx")).resolve()
    if not model_path.is_relative_to(package_dir) or not model_path.is_file():
        raise HTTPException(status_code=404, detail="Model artifact is unavailable")

    return FileResponse(
        path=model_path,
        media_type="application/octet-stream",
        filename=f"{model_version}.onnx"
    )
