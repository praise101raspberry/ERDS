from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class Location(BaseModel):
    latitude: Latitude
    longitude: Longitude


class MapIncident(Location):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_number: str
    incident_type: str
    priority: str
    status: str
    address: str


class AddressSearch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    address: str = Field(min_length=3, max_length=255)


class AddressMatch(Location):
    name: str
