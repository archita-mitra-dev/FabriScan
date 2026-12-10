"""Maruti FabriScan - Supplier Schemas.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, ConfigDict


class SupplierCreate(BaseModel):
    supplier_code: str = Field(..., max_length=32, description="Vendor code, e.g. 'TATA_STEEL_BOKARO'")
    supplier_name: str = Field(..., max_length=128, description="Vendor business name, e.g. 'Tata Steel Limited - Bokaro'")
    contact_email: Optional[EmailStr] = Field(None, description="Quality contact email")
    is_active: bool = Field(default=True)


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    supplier_code: str
    supplier_name: str
    contact_email: Optional[str] = None
    is_active: bool
    created_at: datetime
