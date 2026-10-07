"""Maruti FabriScan - Database Health Check Utilities.
"""

from typing import Dict, Any
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.logging import logger


async def check_database_health(session: AsyncSession) -> Dict[str, Any]:
    """Executes a ping query and determines TimescaleDB availability."""
    try:
        result = await session.execute(text("SELECT 1;"))
        scalar = result.scalar()
        is_healthy = scalar == 1

        # Check TimescaleDB hypertable if on PostgreSQL
        timescale_active = False
        try:
            ts_check = await session.execute(text(
                "SELECT count(*) FROM _timescaledb_catalog.hypertable WHERE table_name = 'inspection_logs';"
            ))
            count = ts_check.scalar()
            timescale_active = count is not None and count > 0
        except Exception:
            timescale_active = False

        return {
            "status": "healthy" if is_healthy else "unhealthy",
            "connected": is_healthy,
            "timescaledb_hypertable_active": timescale_active
        }
    except Exception as e:
        logger.error("Database health check failed: %s", e)
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e)
        }
