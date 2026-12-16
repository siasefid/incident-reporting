from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DestinationReceipt(BaseModel):
    key: str
    label: str


class IncidentType(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    description: str
    recognition_indicators: list[str]
    practical_examples: list[str]
    recommended_actions: list[str]
    actions_to_avoid: list[str]
    next_step_instructions: str
    destination: DestinationReceipt


class IncidentTypesResponse(BaseModel):
    incident_types: list[IncidentType]


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    incident_type: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=2000)
    noticed_at: datetime | None = None
    affected_resource: str | None = Field(default=None, max_length=500)
    actions_taken: str | None = Field(default=None, max_length=1000)

    @field_validator("noticed_at", "affected_resource", "actions_taken", mode="before")
    @classmethod
    def blank_optional_is_unknown(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class ReportReceipt(BaseModel):
    id: str
    submitted_at: datetime
    incident_type: str
    destination: DestinationReceipt
    next_step_instructions: str
    storage_notice: str
