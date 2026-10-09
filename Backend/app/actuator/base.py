"""Maruti FabriScan - Industrial Actuator Gateway Abstraction.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.4, 5.2 (IF-HW-02), 5.3.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime, timezone


class ActuatorGateway(ABC):
    """Abstract base gateway for industrial hardware pneumatic ejector interlocks."""

    @abstractmethod
    async def connect(self) -> bool:
        """Establishes connection to the industrial actuator bridge."""
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Terminates gateway connection."""
        pass

    @abstractmethod
    async def trigger_rejection(
        self,
        line_id: str,
        duration_ms: int = 250,
        command_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Dispatches pneumatic reject trip pulse within the strict sub-20ms latency budget.
        
        Args:
            line_id: Production line identifier (e.g. 'LINE_04')
            duration_ms: Solenoid energize duration in milliseconds (default: 250)
            command_id: Unique idempotent command reference ID

        Returns:
            Dict containing execution status, timestamp_us, and ACK details.
        """
        pass

    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        """Returns hardware connectivity and operational state."""
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        """Returns True if the gateway communication link is healthy."""
        pass
