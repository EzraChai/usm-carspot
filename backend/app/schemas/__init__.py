
from pydantic import BaseModel, ConfigDict, Field


class ZoneCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None


class ZoneUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    is_active: bool | None = None


class ZoneResponse(BaseModel):
    id: int
    name: str
    description: str | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class BayCreate(BaseModel):
    zone_id: int
    bay_type_id: int
    bay_code: str = Field(min_length=1, max_length=30)


class BayUpdate(BaseModel):
    zone_id: int | None = None
    bay_type_id: int | None = None
    bay_code: str | None = Field(default=None, min_length=1, max_length=30)
    is_active: bool | None = None


class BayResponse(BaseModel):
    id: int
    zone_id: int
    bay_type_id: int
    bay_code: str
    current_status: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class BayTypeResponse(BaseModel):
    id: int
    name: str
    description: str | None

    model_config = ConfigDict(from_attributes=True)
