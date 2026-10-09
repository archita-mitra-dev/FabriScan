"""Maruti FabriScan - Core Constants and Enums.
Strictly aligns with MSIL-FS-SRS-2026-V1.0.
"""

from enum import Enum


class DefectClass(str, Enum):
    """The six authoritative defect classes specified by the SRS."""
    CRAZING = "crazing"
    INCLUSION = "inclusion"
    PATCHES = "patches"
    PITTED_SURFACE = "pitted_surface"
    ROLLED_IN_SCALE = "rolled_in_scale"
    SCRATCHES = "scratches"


class SeverityLevel(str, Enum):
    """Authoritative severity classification levels."""
    MINOR = "MINOR"
    MAJOR = "MAJOR"
    CRITICAL = "CRITICAL"


class PanelSeverityLevel(str, Enum):
    """Panel-level severity levels including defect-free state."""
    NONE = "NONE"
    MINOR = "MINOR"
    MAJOR = "MAJOR"
    CRITICAL = "CRITICAL"


class UserRole(str, Enum):
    """The four operational personas defined in SRS Section 3.3."""
    LINE_QC_INSPECTOR = "LINE_QC_INSPECTOR"
    PLANT_QA_SUPERVISOR = "PLANT_QA_SUPERVISOR"
    SUPPLIER_QA = "SUPPLIER_QA"
    SYSTEM_ADMINISTRATOR = "SYSTEM_ADMINISTRATOR"


class LineStatus(str, Enum):
    """Plant production line status."""
    RUNNING = "RUNNING"
    WARNING = "WARNING"
    LINE_INTERRUPT_WARNING = "LINE_INTERRUPT_WARNING"
    STOPPED = "STOPPED"
    MAINTENANCE = "MAINTENANCE"
    OFFLINE = "OFFLINE"


class BatchStatus(str, Enum):
    """Batch lifecycle states."""
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    HOLD = "HOLD"
    CLOSED = "CLOSED"


class DebitNoteStatus(str, Enum):
    """Vendor debit note settlement status."""
    GENERATED = "GENERATED"
    DISPUTED = "DISPUTED"
    SETTLED = "SETTLED"
    CANCELLED = "CANCELLED"


class ActuatorState(str, Enum):
    """Industrial rejection actuator state machine states."""
    READY = "READY"
    REJECTION_REQUESTED = "REJECTION_REQUESTED"
    VALIDATING = "VALIDATING"
    DISPATCHED = "DISPATCHED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    COMPLETED = "COMPLETED"
    ACTUATOR_FAULT = "ACTUATOR_FAULT"


class AuditEventType(str, Enum):
    """IATF 16949 Section 8.5.2 compliance audit event types."""
    INSPECTION_RECORDED = "INSPECTION_RECORDED"
    REJECTION_ACTUATED = "REJECTION_ACTUATED"
    MANUAL_OVERRIDE = "MANUAL_OVERRIDE"
    CALIBRATION_CHANGED = "CALIBRATION_CHANGED"
    THRESHOLD_CHANGED = "THRESHOLD_CHANGED"
    MODEL_ACTIVATED = "MODEL_ACTIVATED"
    USER_LOGIN = "USER_LOGIN"
    USER_ROLE_CHANGED = "USER_ROLE_CHANGED"
    LINE_STATE_CHANGED = "LINE_STATE_CHANGED"
    ACTUATOR_COMMAND = "ACTUATOR_COMMAND"
    ACTUATOR_FAULT = "ACTUATOR_FAULT"
    BATCH_STATE_CHANGED = "BATCH_STATE_CHANGED"
    DEBIT_NOTE_GENERATED = "DEBIT_NOTE_GENERATED"


# Authoritative quality threshold parameters
PPM_NCR_THRESHOLD: float = 50.0  # FR-VND-02: defect rate > 50 PPM triggers automated NCR
DEFAULT_CONFIDENCE_THRESHOLD: float = 0.40  # FR-INF-03
DEFAULT_IOU_THRESHOLD: float = 0.45  # FR-INF-03
DEFAULT_MASK_THRESHOLD: float = 0.50
DEFAULT_MAJOR_DEFECT_REJECT_COUNT: int = 3  # >= 3 Major defects trigger rejection
DEFAULT_MAX_ACTUATOR_DURATION_MS: int = 1000
DEFAULT_MIN_ACTUATOR_DURATION_MS: int = 50
DEFAULT_REJECTION_DURATION_MS: int = 250  # SRS specification duration
