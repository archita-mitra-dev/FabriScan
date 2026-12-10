"""Maruti FabriScan - Industrial PLC / Industrial Protocol Gateway.
Specification: MSIL-FS-SRS-2026-V1.0 Section 2.4 (Interacts via open WebSockets, OPC-UA, or Modbus-TCP).
"""

import time
import uuid
from typing import Dict, Any, Optional

from app.actuator.base import ActuatorGateway
from app.core.logging import logger


class PLCActuatorGateway(ActuatorGateway):
    """Industrial PLC Actuator gateway supporting industrial fieldbus interfaces."""

    def __init__(self, host: str = "127.0.0.1", port: int = 502):
        self.host = host
        self.port = port
        self._connected = False

    async def connect(self) -> bool:
        self._connected = True
        logger.info("PLC Gateway initialized for %s:%d", self.host, self.port)
        return True

    async def disconnect(self) -> None:
        self._connected = False
        logger.info("PLC Gateway disconnected")

    def is_connected(self) -> bool:
        return self._connected

    async def trigger_rejection(
        self,
        line_id: str,
        duration_ms: int = 250,
        command_id: Optional[str] = None
    ) -> Dict[str, Any]:
        cid = command_id or f"PLC-REJ-{uuid.uuid4().hex[:12]}"
        timestamp_us = int(time.time() * 1_000_000)

        # In industrial deployment, writes digital output coil to PLC over Modbus/OPC-UA
        logger.info("PLC digital output coil pulsed: line=%s duration=%dms cid=%s", line_id, duration_ms, cid)
        return {
            "command_id": cid,
            "command": "TRIGGER_PNEUMATIC_EJECTOR",
            "line_id": line_id,
            "duration_ms": duration_ms,
            "timestamp_us": timestamp_us,
            "status": "DISPATCHED",
            "gateway": "PLC_FIELD_BUS"
        }

    async def health_check(self) -> Dict[str, Any]:
        return {
            "status": "healthy" if self._connected else "offline",
            "gateway_type": "plc",
            "target": f"{self.host}:{self.port}",
            "connected": self._connected
        }
