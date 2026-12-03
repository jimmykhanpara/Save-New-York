"""Pydantic v2 request and response validation schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RoleType = Literal["citizen", "coordinator", "reporter", "responder"]
BoroughType = Literal["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]
SeverityType = Literal["Critical", "High", "Medium", "Low"]
CategoryType = Literal[
    "Fire",
    "Medical Emergency",
    "Structural Collapse",
    "Explosion",
    "Accident",
    "Natural Disaster",
    "Other Emergencies",
]
DepartmentType = Literal["Fire", "Medical", "Police", "Disaster Response"]


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)
    role_pin: str | None = Field(default=None, pattern=r"^\d{4}$")


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str | None = Field(default=None, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: RoleType = "citizen"
    role_pin: str | None = Field(default=None, pattern=r"^\d{4}$")
    personnel_id: int | None = Field(default=None, ge=1)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: str | None = Field(default=None, max_length=120)
    current_password: str | None = None
    new_password: str | None = Field(default=None, min_length=6, max_length=128)


class OAuthCompleteRequest(BaseModel):
    provider: Literal["google", "apple"]
    email: str = Field(..., min_length=5, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=120)


class IncidentCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    incident_type: CategoryType = "Fire"
    severity: SeverityType = "Medium"
    borough: BoroughType = "Manhattan"
    location_text: str = Field(..., min_length=2, max_length=240)
    description: str = Field(..., min_length=3, max_length=4000)
    people_affected: int = Field(default=1, ge=1, le=50000)
    potential_injuries: int = Field(default=0, ge=0, le=50000)
    structural_danger: bool = False
    reporter_name: str | None = Field(default=None, max_length=120)
    media_url: str | None = Field(default=None, max_length=500)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


class IncidentUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    borough: BoroughType | None = None
    location_text: str | None = Field(default=None, min_length=2, max_length=240)
    description: str | None = Field(default=None, min_length=3, max_length=4000)
    people_affected: int | None = Field(default=None, ge=1, le=50000)
    potential_injuries: int | None = Field(default=None, ge=0, le=50000)
    structural_danger: bool | None = None
    note: str = Field(default="", max_length=500)


class NoteCreateRequest(BaseModel):
    note: str = Field(..., min_length=2, max_length=1000)


class TriageRequest(BaseModel):
    severity: SeverityType
    people_affected: int = Field(..., ge=1, le=50000)
    verified: bool = True


class AssignUnitRequest(BaseModel):
    personnel_id: int = Field(..., ge=1)
    department: DepartmentType | None = None


class StatusUpdateRequest(BaseModel):
    status: Literal["Dispatched", "Accepted", "En Route", "On Scene", "In Progress", "Resolved"]
    note: str = Field(default="", max_length=1000)


class MergeRequest(BaseModel):
    source_incident_id: int = Field(..., ge=1)


class PersonnelCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    department: DepartmentType
    role_type: Literal["Commander", "Rescue Unit"] = "Rescue Unit"
    team_size: int = Field(default=4, ge=1, le=50)
    vehicle: str = Field(..., min_length=2, max_length=120)
    radio_channel: str = Field(..., min_length=2, max_length=32)
    borough: BoroughType = "Manhattan"


class PersonnelStatusRequest(BaseModel):
    status: Literal["Available", "Assigned", "En Route", "On Scene", "On Operation", "On Leave"]
