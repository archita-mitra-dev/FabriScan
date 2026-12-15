"""Maruti FabriScan - Application Lifespan & Initialization Lifecycle.
"""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.batch import BatchRecord
from app.models.calibration import CalibrationConfig
from app.models.plant_line import PlantLine
from app.models.supplier import Supplier
from app.core.constants import BatchStatus
from app.utils.timestamps import now_utc

from app.core.config import settings
from app.core.logging import setup_logging, logger
from app.database.session import init_db, async_engine, AsyncSessionLocal
from app.services.authentication_service import AuthenticationService
from app.actuator.state_machine import actuator_coordinator


async def seed_demo_inspection_data(session: AsyncSession):
    """Create the line, supplier, calibration, and batches needed by demo UI."""
    line = await session.get(PlantLine, "LINE_04")
    if line is None:
        session.add(PlantLine(
            line_id="LINE_04",
            plant_code="MANESAR_PLANT_1",
            station_name="PRESS_SHOP_STATION_04",
            is_active=True
        ))

    supplier = await session.get(Supplier, "TATA_STEEL_BOKARO")
    if supplier is None:
        session.add(Supplier(
            supplier_code="TATA_STEEL_BOKARO",
            supplier_name="Tata Steel Bokaro",
            is_active=True
        ))

    await session.flush()

    # BATCH-LOCAL-01 is the frontend's out-of-box selected demo batch;
    # retain the dated batch for local development and existing workflows.
    for batch_id in ("BATCH-2026-10-A", "BATCH-LOCAL-01"):
        batch = await session.get(BatchRecord, batch_id)
        if batch is None:
            session.add(BatchRecord(
                batch_id=batch_id,
                line_id="LINE_04",
                supplier_code="TATA_STEEL_BOKARO",
                material_grade="EDD_HIGH_TENSILE",
                status=BatchStatus.ACTIVE.value,
                start_time=now_utc(),
                total_inspected=0,
                total_defects=0,
                total_rejected=0
            ))

    calibration = await session.scalar(
        select(CalibrationConfig).where(CalibrationConfig.camera_id == "CAM-01").limit(1)
    )
    if calibration is None:
        session.add(CalibrationConfig(
            camera_id="CAM-01",
            station_id="STATION-MANESAR-PS04",
            pixels_per_mm=12.42,
            version=1,
            status="ACTIVE",
            change_reason="Development demo baseline; replace with measured camera calibration."
        ))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handles startup initialization and graceful shutdown."""
    # 1. Initialize logging
    setup_logging(settings.LOG_LEVEL)
    logger.info("Starting Maruti FabriScan Backend [Environment: %s]", settings.APP_ENV)

    # 2. Initialize database schema & hypertable
    for attempt in range(1, 31):
        try:
            await init_db(async_engine)
            logger.info("Database schema validated and ready")
            break
        except (DBAPIError, OSError) as exc:
            if isinstance(exc, DBAPIError) and not exc.connection_invalidated:
                raise
            if attempt == 30:
                logger.exception("Database initialization failed after 30 attempts")
                raise
            logger.warning(
                "Database is not ready (attempt %d/30); retrying in 2 seconds",
                attempt,
            )
            await asyncio.sleep(2)

    # 3. Seed default operational users if required
    try:
        async with AsyncSessionLocal() as session:
            auth_service = AuthenticationService(session)
            await auth_service.seed_default_users()
            await session.commit()
    except Exception as e:
        logger.warning("Default user seeding notice: %s", e)

    # 4. Seed matching demo references in development and explicitly enabled
    # production demo deployments. The live UI starts with BATCH-LOCAL-01 and
    # requests calibration for CAM-01, so both must exist server-side.
    if settings.APP_ENV == "development" or settings.ENABLE_DEMO_ACCOUNTS:
        try:
            async with AsyncSessionLocal() as session:
                await seed_demo_inspection_data(session)
                await session.commit()
            logger.info("Demo inspection line, supplier, batches, and calibration are ready")
        except Exception:
            logger.exception("Development inspection data initialization failed")
            raise

    # 5. Connect actuator gateway
    try:
        await actuator_coordinator.gateway.connect()
    except Exception as e:
        logger.error("Failed to connect actuator gateway: %s", e)

    yield

    # Shutdown
    logger.info("Shutting down Maruti FabriScan Backend...")
    try:
        await actuator_coordinator.gateway.disconnect()
        await async_engine.dispose()
    except Exception as e:
        logger.error("Error during graceful shutdown: %s", e)
