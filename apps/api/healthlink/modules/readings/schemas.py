from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Measurement(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    metric: Literal["weight", "pulse"]
    value: float = Field(gt=0, allow_inf_nan=False, strict=True)
    unit: Literal["kg", "bpm"]
    observed_at: AwareDatetime
    source: Literal["manual", "device"]
    assignment: UUID | None = None
    replaces: UUID | None = None

    @model_validator(mode="after")
    def check_unit(self):
        if self.unit != {"weight": "kg", "pulse": "bpm"}[self.metric]:
            raise ValueError("Unsupported unit for metric")
        return self


class Reading(Measurement):
    reading_id: UUID
    recorded_at: datetime


class Alert(BaseModel):
    event_id: UUID
    assignment: UUID
    display_name: str | None
    metric: str
    value: float
    unit: str
    source: str
    observed_at: datetime
    rule: str
    due_at: datetime
    overdue: bool
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    outcome: str | None


class Resolution(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["Reviewed", "Follow-up requested"]
