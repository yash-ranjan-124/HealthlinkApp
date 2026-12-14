from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Edit(Input):
    display_name: str = Field(min_length=1, max_length=80)
    language: str = Field(min_length=1, max_length=40)


class Condition(Input):
    label: str = Field(min_length=1, max_length=90)
    effective: date

    @field_validator("effective")
    @classmethod
    def not_future(cls, value):
        if value > date.today():
            raise ValueError("Choose today or an earlier date")
        return value


class History(Condition):
    source: str
    entry_id: UUID


class ProfileView(BaseModel):
    display_name: str
    language: str
    version: int
    conditions: list[History]


class Staff(BaseModel):
    actor: UUID
    display_name: str
    specialty: str
    available: bool
    kind: Literal["coach", "provider"]


class Invite(Input):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    kind: Literal["coach", "provider", "research"]


class InvitationView(Invite):
    invite_id: UUID
    expires_at: datetime
    revoked: bool
