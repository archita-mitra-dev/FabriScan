"""Maruti FabriScan - Authentication and User Schemas.
"""

from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from app.core.constants import UserRole


class LoginRequest(BaseModel):
    username: str = Field(..., description="Operator or Supervisor username")
    password: str = Field(..., description="Account secret password")


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=128)
    role: UserRole
    supplier_code: Optional[str] = Field(None, description="Required if role is SUPPLIER_QA")
    station_scope: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    username: str
    email: str
    full_name: str
    role: str
    supplier_code: Optional[str] = None
    station_scope: Optional[str] = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
