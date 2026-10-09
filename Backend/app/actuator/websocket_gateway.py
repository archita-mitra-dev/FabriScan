"""Maruti FabriScan - WebSocket Industrial Actuator Gateway.
Dispatches trigger pulses to edge microcontroller relays over the WebSocket rejection relay.
"""

import time
import uuid
from typing import Dict, Any, Optional

from app.actuator.base import ActuatorGateway
from app.websocket.manager import ws_manager
from app.core.logging import logger


class WebSocketActuatorGateway(ActuatorGateway):
    """Actuator gateway dispatching rejection pulses over low-latency WebSockets."""

    def __init__(self):
        self._connected = True

    async def connect(self) -> bool:
        self._connected = True
        return True

    async def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected and ws_manager.get_connection_count() > 0

    async def trigger_rejection(
        self,
        line_id: str,
        duration_ms: int = 250,
        command_id: Optional[str] = None
    ) -> Dict[str, Any]:
        cid = command_id or f"WS-REJ-{uuid.uuid4().hex[:12]}"
        timestamp_us = int(time.time() * 1_000_000)

        payload = {
            "command": "TRIGGER_PNEUMATIC_EJECTOR",
            "line_id": line_id,
            "duration_ms": duration_ms,
            "timestamp_us": timestamp_us,
            "command_id": cid
        }

        success = await ws_manager.send_command(line_id, payload)
        if not success:
            logger.warning("Actuator trigger sent but no client connected for line %s", line_id)
            return {
                "command_id": cid,
                "command": "TRIGGER_PNEUMATIC_EJECTOR",
                "line_id": line_id,
                "duration_ms": duration_ms,
                "timestamp_us": timestamp_us,
                "status": "DISPATCHED_NO_CLIENT",
                "acknowledged": False
            }

        return {
            "command_id": cid,
            "command": "TRIGGER_PNEUMATIC_EJECTOR",
            "line_id": line_id,
            "duration_ms": duration_ms,
            "timestamp_us": timestamp_us,
            "status": "DISPATCHED",
            "acknowledged": True
        }

    async def health_check(self) -> Dict[str, Any]:
        count = ws_manager.get_connection_count()
        return {
            "status": "healthy" if count > 0 else "degraded",
            "gateway_type": "websocket",
            "connected": self._connected,
            "active_clients_count": count
        }
