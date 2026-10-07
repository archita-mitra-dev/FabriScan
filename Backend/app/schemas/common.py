"""Maruti FabriScan - Common API Schemas and Error Envelopes.
"""

from typing import Generic, TypeVar, Optional, Any, Dict
from pydantic import BaseModel, Field

DataT = TypeVar("DataT")


class ErrorDetail(BaseModel):
    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable explanation")
    request_id: Optional[str] = Field(None, description="Unique correlation request ID")
    details: Optional[Dict[str, Any]] = Field(None, description="Auxiliary debugging information")


class ErrorResponse(BaseModel):
    error: ErrorDetail


class StandardResponse(BaseModel, Generic[DataT]):
    success: bool = True
    data: DataT
    message: Optional[str] = None
