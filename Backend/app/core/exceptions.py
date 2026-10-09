"""Maruti FabriScan - Custom Exceptions and Error Definitions.
"""

from typing import Optional, Dict, Any


class FabriScanException(Exception):
    """Base exception for all FabriScan domain errors."""
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_SERVER_ERROR",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class EntityNotFoundException(FabriScanException):
    def __init__(self, message: str, entity_name: str, entity_id: str):
        super().__init__(
            message=message,
            code=f"{entity_name.upper()}_NOT_FOUND",
            status_code=404,
            details={"entity": entity_name, "id": entity_id}
        )


class BatchNotActiveException(FabriScanException):
    def __init__(self, batch_id: str, status: str):
        super().__init__(
            message=f"Batch '{batch_id}' is not in ACTIVE state (current: {status})",
            code="BATCH_NOT_ACTIVE",
            status_code=400,
            details={"batch_id": batch_id, "current_status": status}
        )


class DuplicateInspectionException(FabriScanException):
    def __init__(self, inspection_id: str):
        super().__init__(
            message=f"Inspection event with ID '{inspection_id}' already exists",
            code="DUPLICATE_INSPECTION_EVENT",
            status_code=409,
            details={"inspection_id": inspection_id}
        )


class ActuatorSafetyException(FabriScanException):
    def __init__(self, message: str, code: str = "ACTUATOR_SAFETY_INTERLOCK"):
        super().__init__(
            message=message,
            code=code,
            status_code=400
        )


class UnauthorizedOperationException(FabriScanException):
    def __init__(self, message: str, required_role: Optional[str] = None):
        super().__init__(
            message=message,
            code="FORBIDDEN_OPERATION",
            status_code=403,
            details={"required_role": required_role} if required_role else {}
        )


class AuthenticationFailedException(FabriScanException):
    def __init__(self, message: str = "Invalid credentials"):
        super().__init__(
            message=message,
            code="AUTHENTICATION_FAILED",
            status_code=401
        )


class InvalidCalibrationException(FabriScanException):
    def __init__(self, message: str):
        super().__init__(
            message=message,
            code="INVALID_CALIBRATION",
            status_code=422
        )


class ReportGenerationException(FabriScanException):
    def __init__(self, message: str):
        super().__init__(
            message=message,
            code="REPORT_GENERATION_FAILED",
            status_code=500
        )
