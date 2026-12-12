"""Maruti FabriScan - WebSocket Rejection Relay Endpoint.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3: ws://:8000/ws/rejection-relay.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from app.websocket.manager import ws_manager
from app.core.logging import logger

router = APIRouter(tags=["WebSocket Rejection Relay"])


@router.websocket("/ws/rejection-relay")
async def rejection_relay_websocket(
    websocket: WebSocket,
    line_id: str = Query("LINE_04", description="Production line identifier to bind")
):
    """Low-latency WebSocket interface for hardware actuator gateways (e.g. Raspberry Pi/ESP32).
    Streams outbound pneumatic ejector trigger pulses and collects hardware ACKs.
    """
    await ws_manager.connect(websocket, line_id)
    try:
        while True:
            # Receive ACK or Heartbeat PING from actuator gateway
            data = await websocket.receive_json()
            msg_type = data.get("type", "ACK")

            if msg_type == "PING":
                await websocket.send_json({"type": "PONG"})
            elif msg_type == "ACK" and "command_id" in data:
                # Hardware ACK response
                ws_manager.register_ack(data["command_id"], data)
                logger.info("Received ACK from hardware gateway line %s: %s", line_id, data)
            else:
                logger.debug("Received message from gateway line %s: %s", line_id, data)

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, line_id)
    except Exception as e:
        logger.error("WebSocket exception on line %s: %s", line_id, e)
        ws_manager.disconnect(websocket, line_id)
