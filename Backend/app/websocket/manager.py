"""Maruti FabriScan - WebSocket Connection Manager.
Manages low-latency WebSocket connections from edge actuator gateways.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3.
"""

import asyncio
from typing import Dict, Set, Optional, Any
from fastapi import WebSocket
from app.core.logging import logger


class WebSocketManager:
    """Connection manager for hardware actuator gateways connecting to ws://:8000/ws/rejection-relay."""

    def __init__(self):
        # Maps line_id -> Set of active WebSocket connections
        self._active_connections: Dict[str, Set[WebSocket]] = {}
        # Maps command_id -> asyncio.Future for ACK resolution
        self._pending_acks: Dict[str, asyncio.Future] = {}

    async def connect(self, websocket: WebSocket, line_id: str) -> None:
        """Registers a new hardware gateway connection."""
        await websocket.accept()
        if line_id not in self._active_connections:
            self._active_connections[line_id] = set()
        self._active_connections[line_id].add(websocket)
        logger.info("Hardware gateway connected for line '%s'. Active connections: %d", line_id, len(self._active_connections[line_id]))

    def disconnect(self, websocket: WebSocket, line_id: str) -> None:
        """Removes a disconnected hardware gateway."""
        if line_id in self._active_connections:
            self._active_connections[line_id].discard(websocket)
            if not self._active_connections[line_id]:
                del self._active_connections[line_id]
        logger.info("Hardware gateway disconnected for line '%s'", line_id)

    def is_line_connected(self, line_id: str) -> bool:
        """Returns True if there is at least one active connection for line_id."""
        return line_id in self._active_connections and len(self._active_connections[line_id]) > 0

    async def send_command(self, line_id: str, message: Dict[str, Any], timeout_ms: float = 100.0) -> bool:
        """Dispatches an outbound rejection command over the WebSocket relay."""
        if not self.is_line_connected(line_id):
            logger.warning("No active actuator connection for line '%s'", line_id)
            return False

        connections = list(self._active_connections[line_id])
        dispatched_any = False
        for ws in connections:
            try:
                await ws.send_json(message)
                dispatched_any = True
            except Exception as e:
                logger.error("Failed to send actuator command to websocket for line %s: %s", line_id, e)

        return dispatched_any

    def register_ack(self, command_id: str, ack_payload: Dict[str, Any]) -> None:
        """Resolves any pending ACK future for a given command_id."""
        if command_id in self._pending_acks:
            fut = self._pending_acks.pop(command_id)
            if not fut.done():
                fut.set_result(ack_payload)

    def get_connection_count(self) -> int:
        return sum(len(conns) for conns in self._active_connections.values())


# Singleton instance
ws_manager = WebSocketManager()
