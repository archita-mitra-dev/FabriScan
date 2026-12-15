import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.core.lifecycle import seed_demo_inspection_data
from app.models.batch import BatchRecord
from app.models.calibration import CalibrationConfig
from app.models.plant_line import PlantLine
from app.models.supplier import Supplier


@pytest.mark.asyncio
async def test_production_demo_inspection_seed_is_idempotent(db_session, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "ENABLE_DEMO_ACCOUNTS", True)

    await seed_demo_inspection_data(db_session)
    await db_session.commit()
    await seed_demo_inspection_data(db_session)
    await db_session.commit()

    assert await db_session.scalar(select(func.count()).select_from(PlantLine)) == 1
    assert await db_session.scalar(select(func.count()).select_from(Supplier)) == 1
    assert await db_session.scalar(select(func.count()).select_from(BatchRecord)) == 2
    assert await db_session.scalar(select(func.count()).select_from(CalibrationConfig)) == 1

    for batch_id in ("BATCH-2026-10-A", "BATCH-LOCAL-01"):
        batch = await db_session.get(BatchRecord, batch_id)
        assert batch is not None
        assert batch.status == "ACTIVE"

    calibration = await db_session.scalar(
        select(CalibrationConfig).where(CalibrationConfig.camera_id == "CAM-01")
    )
    assert calibration is not None
    assert calibration.status == "ACTIVE"
