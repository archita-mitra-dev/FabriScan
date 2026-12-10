"""Maruti FabriScan - Pagination Utilities.
"""

from typing import Generic, TypeVar, List
from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationParams(BaseModel):
    limit: int = Field(default=50, ge=1, le=500, description="Items per page (max 500)")
    offset: int = Field(default=0, ge=0, description="Item offset index")


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    limit: int
    offset: int
    has_more: bool
