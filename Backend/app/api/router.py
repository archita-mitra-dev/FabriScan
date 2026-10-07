"""Maruti FabriScan - Central API Router.
Aggregates all versioned REST endpoints under /api/v1/.
"""

from fastapi import APIRouter

from app.api.v1.inspections import router as inspections_router
from app.api.v1.batches import router as batches_router
from app.api.v1.lines import router as lines_router
from app.api.v1.suppliers import router as suppliers_router
from app.api.v1.reports import router as reports_router
from app.api.v1.calibration import router as calibration_router
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.health import router as health_router
from app.api.v1.system import router as system_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(inspections_router)
api_router.include_router(batches_router)
api_router.include_router(lines_router)
api_router.include_router(suppliers_router)
api_router.include_router(reports_router)
api_router.include_router(calibration_router)
api_router.include_router(users_router)
api_router.include_router(health_router)
api_router.include_router(system_router)
