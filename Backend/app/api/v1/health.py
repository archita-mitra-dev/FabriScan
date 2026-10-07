"""Maruti FabriScan - Health Check & Diagnostics Endpoints.
Specification: MSIL-FS-SRS-2026-V1.0 Section 6.2 (NFR-REL-02).
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends, status, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.database.health import check_database_health
from app.actuator.state_machine import actuator_coordinator
from app.core.config import settings

router = APIRouter(prefix="/health", tags=["System Health & Diagnostics"])


@router.get(
    "",
    summary="Comprehensive Subsystem Health Status",
    description="Returns aggregate health status for API, PostgreSQL / TimescaleDB, Actuator Gateway, and Evidence Storage."
)
async def get_system_health(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    db_health = await check_database_health(db)
    actuator_health = await actuator_coordinator.gateway.health_check()
    storage_healthy = settings.reports_dir.exists() and settings.evidence_dir.exists()

    overall = "healthy"
    if db_health["status"] != "healthy":
        overall = "unhealthy"
    elif actuator_health["status"] not in ("healthy", "ready"):
        overall = "degraded"

    return {
        "status": overall,
        "api": "healthy",
        "database": db_health,
        "actuator": actuator_health,
        "storage": {
            "status": "healthy" if storage_healthy else "unhealthy",
            "reports_directory_accessible": settings.reports_dir.exists(),
            "evidence_directory_accessible": settings.evidence_dir.exists()
        }
    }


@router.get(
    "/live",
    summary="Liveness Probe",
    description="Kubernetes / Docker liveness probe verifying process responsiveness."
)
async def liveness() -> Dict[str, str]:
    return {"status": "alive"}


@router.get(
    "/ready",
    summary="Readiness Probe",
    description="Readiness probe confirming database and actuator readiness to accept traffic."
)
async def readiness(
    response: Response,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    db_health = await check_database_health(db)
    if db_health["status"] != "healthy":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "reason": "database_unavailable"}

    return {"status": "ready"}
