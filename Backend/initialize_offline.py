"""Create the minimum locally commissioned references for a standalone install."""
import asyncio
import os

from sqlalchemy import select

from app.core.constants import BatchStatus
from app.database.session import AsyncSessionLocal, async_engine, init_db
from app.models.batch import BatchRecord
from app.models.calibration import CalibrationConfig
from app.models.plant_line import PlantLine
from app.models.supplier import Supplier
from app.models.user import User
from app.core.constants import UserRole
from app.core.security import hash_password
from app.utils.timestamps import now_utc


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required setup value: {name}")
    return value


async def main() -> None:
    line_id = required("FABRISCAN_LINE_ID")
    plant_code = required("FABRISCAN_PLANT_CODE")
    station_id = required("FABRISCAN_STATION_ID")
    supplier_code = required("FABRISCAN_SUPPLIER_CODE")
    supplier_name = required("FABRISCAN_SUPPLIER_NAME")
    batch_id = required("FABRISCAN_BATCH_ID")
    material_grade = required("FABRISCAN_MATERIAL_GRADE")
    pixels_per_mm = float(required("FABRISCAN_PIXELS_PER_MM"))
    admin_password = required("FABRISCAN_INITIAL_ADMIN_PASSWORD")
    if pixels_per_mm <= 0:
        raise ValueError("FABRISCAN_PIXELS_PER_MM must be a measured positive value.")
    if len(admin_password) < 12:
        raise ValueError("The initial administrator password must be at least 12 characters.")

    await init_db(async_engine)
    async with AsyncSessionLocal() as session:
        if await session.scalar(select(User.user_id).limit(1)) is None:
            session.add(User(
                username="admin",
                email="admin@localhost",
                password_hash=hash_password(admin_password),
                full_name="Local System Administrator",
                role=UserRole.SYSTEM_ADMINISTRATOR.value,
                is_active=True,
                created_at=now_utc(),
            ))
        line = await session.get(PlantLine, line_id)
        if line is None:
            session.add(PlantLine(line_id=line_id, plant_code=plant_code, station_name=station_id, is_active=True))
        supplier = await session.get(Supplier, supplier_code)
        if supplier is None:
            session.add(Supplier(supplier_code=supplier_code, supplier_name=supplier_name, is_active=True))
        await session.flush()

        batch = await session.get(BatchRecord, batch_id)
        if batch is None:
            session.add(BatchRecord(
                batch_id=batch_id,
                line_id=line_id,
                supplier_code=supplier_code,
                material_grade=material_grade,
                status=BatchStatus.ACTIVE.value,
                start_time=now_utc(),
                total_inspected=0,
                total_defects=0,
                total_rejected=0,
            ))

        active_calibration = await session.scalar(
            select(CalibrationConfig).where(
                CalibrationConfig.camera_id == "CAM-01",
                CalibrationConfig.status == "ACTIVE",
            ).limit(1)
        )
        if active_calibration is None:
            session.add(CalibrationConfig(
                camera_id="CAM-01",
                station_id=station_id,
                pixels_per_mm=pixels_per_mm,
                version=1,
                status="ACTIVE",
                change_reason="Measured during offline workstation commissioning.",
                effective_from=now_utc(),
            ))
        await session.commit()
    await async_engine.dispose()
    print(f"Offline references ready: line={line_id}, batch={batch_id}, camera=CAM-01.")
    print("Set the same batch ID in the FabriScan Start Batch dialog before recording inspections.")


if __name__ == "__main__":
    asyncio.run(main())
