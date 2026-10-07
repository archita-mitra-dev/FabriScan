"""Maruti FabriScan - Plant Line Schemas.
"""

from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class PlantLineCreate(BaseModel):
    line_id: str = Field(..., max_length=32, description="Line identifier, e.g. 'LINE_04'")
    plant_code: str = Field(..., max_length=16, description="Plant code, e.g. 'MANESAR_PLANT_1'")
    station_name: str = Field(..., max_length=64, description="Station designation, e.g. 'PRESS_SHOP_STATION_04'")
    is_active: bool = Field(default=True)


class PlantLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line_id: str
    plant_code: str
    station_name: str
    is_active: bool
    created_at: datetime
