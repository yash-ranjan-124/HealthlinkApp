"""Typed runtime mappings. Alembic owns constraints, defaults and RLS policies."""
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, MetaData
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(schema="healthlink")
    type_annotation_map = {datetime: DateTime(timezone=True)}


class Challenge(Base):
    __tablename__ = "challenge"
    digest: Mapped[str] = mapped_column(primary_key=True)
    expires_at: Mapped[datetime]


class BrowserSession(Base):
    auth_time: Mapped[int | None]
    __tablename__ = "browser_session"
    digest: Mapped[str] = mapped_column(primary_key=True)
    issuer: Mapped[str]
    subject: Mapped[str]
    staff: Mapped[bool]
    expires_at: Mapped[datetime]
    touched_at: Mapped[datetime]


class Organization(Base):
    __tablename__ = "organization"
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    active: Mapped[bool]


class Principal(Base):
    __tablename__ = "principal"
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    issuer: Mapped[str]
    subject: Mapped[str]
    active: Mapped[bool]


class Membership(Base):
    __tablename__ = "membership"
    clinic_id: Mapped[UUID] = mapped_column(ForeignKey("organization.clinic_id"), primary_key=True)
    actor: Mapped[UUID] = mapped_column(ForeignKey("principal.actor"), primary_key=True)
    active: Mapped[bool]


def member_key(actor="actor"):
    return ForeignKeyConstraint(["clinic_id", actor], ["membership.clinic_id", "membership.actor"])


class Credential(Base):
    __tablename__ = "staff_credential"
    __table_args__ = (member_key(),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    valid_until: Mapped[datetime]


class Grant(Base):
    __tablename__ = "role_grant"
    __table_args__ = (member_key(), member_key("proposed_by"), member_key("approved_by"))
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(primary_key=True)
    seeded: Mapped[bool]
    proposed_by: Mapped[UUID | None]
    approved_by: Mapped[UUID | None]
    revoked_at: Mapped[datetime | None]


class Decision(Base):
    __tablename__ = "audit_event"
    request_id: Mapped[UUID] = mapped_column(primary_key=True)
    clinic_id: Mapped[UUID]
    actor: Mapped[UUID | None]
    reference: Mapped[UUID]
    action: Mapped[str]
    purpose: Mapped[str]
    allowed: Mapped[bool]
    occurred_at: Mapped[datetime]


class Event(Base):
    __tablename__ = "outbox"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("audit_event.request_id"), primary_key=True)
    kind: Mapped[str]
    created_at: Mapped[datetime]
    delivered_at: Mapped[datetime | None]


class Receipt(Base):
    __tablename__ = "receipt"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("outbox.event_id"), primary_key=True)
    received_at: Mapped[datetime]


class PatientProfile(Base):
    __tablename__ = "patient_profile"
    __table_args__ = (member_key(),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    display_name: Mapped[str]
    language: Mapped[str]
    version: Mapped[int]


class ConditionEntry(Base):
    __tablename__ = "condition_entry"
    __table_args__ = (member_key(),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    entry_id: Mapped[UUID] = mapped_column(primary_key=True)
    label: Mapped[str]
    effective: Mapped[date]
    source: Mapped[str]


class StaffListing(Base):
    __tablename__ = "staff_listing"
    __table_args__ = (member_key(),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    display_name: Mapped[str]
    specialty: Mapped[str]
    available: Mapped[bool]


class Invitation(Base):
    __tablename__ = "invitation"
    __table_args__ = (member_key(),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    invite_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID]
    email: Mapped[str]
    kind: Mapped[str]
    expires_at: Mapped[datetime]
    revoked: Mapped[bool]


class CoachSkill(Base):
    __tablename__ = "coach_skill"
    __table_args__ = (member_key("coach"),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    coach: Mapped[UUID] = mapped_column(primary_key=True)
    skill: Mapped[str] = mapped_column(primary_key=True)
    approved: Mapped[bool]


class CareRequest(Base):
    __tablename__ = "care_request"
    __table_args__ = (
        ForeignKeyConstraint(["clinic_id", "patient", "condition_id"],
                             ["condition_entry.clinic_id", "condition_entry.actor", "condition_entry.entry_id"]),
        ForeignKeyConstraint(["clinic_id", "coach", "skill"],
                             ["coach_skill.clinic_id", "coach_skill.coach", "coach_skill.skill"]),
    )
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    request_id: Mapped[UUID] = mapped_column(primary_key=True)
    patient: Mapped[UUID]
    coach: Mapped[UUID]
    condition_id: Mapped[UUID]
    skill: Mapped[str]
    status: Mapped[str]
    reason: Mapped[str | None]
    created_at: Mapped[datetime]
    accepted_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]


class Observation(Base):
    __tablename__ = "observation"
    __table_args__ = (
        member_key("patient"),
        ForeignKeyConstraint(["clinic_id", "assignment"], ["care_request.clinic_id", "care_request.request_id"]),
        ForeignKeyConstraint(["clinic_id", "patient", "replaces"],
                             ["observation.clinic_id", "observation.patient", "observation.reading_id"]),
    )
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    patient: Mapped[UUID] = mapped_column(primary_key=True)
    reading_id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID] = mapped_column(unique=True)
    assignment: Mapped[UUID | None]
    replaces: Mapped[UUID | None]
    metric: Mapped[str]
    value: Mapped[float]
    unit: Mapped[str]
    source: Mapped[str]
    observed_at: Mapped[datetime]
    recorded_at: Mapped[datetime]


class ReviewTask(Base):
    __tablename__ = "review_task"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("observation.event_id"), primary_key=True)
    rule: Mapped[str]
    due_at: Mapped[datetime]
    acknowledged_at: Mapped[datetime | None]
    owner: Mapped[UUID | None]
    resolved_at: Mapped[datetime | None]
    outcome: Mapped[str | None]


class VisitSlot(Base):
    __tablename__ = "visit_slot"
    __table_args__ = (member_key("staff"),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    slot_id: Mapped[UUID] = mapped_column(primary_key=True)
    staff: Mapped[UUID]
    starts: Mapped[datetime]
    ends: Mapped[datetime]


def visit_key():
    return ForeignKeyConstraint(["clinic_id", "visit_id"], ["visit.clinic_id", "visit.visit_id"])


class Visit(Base):
    __tablename__ = "visit"
    __table_args__ = (member_key("patient"), ForeignKeyConstraint(
        ["clinic_id", "slot_id"], ["visit_slot.clinic_id", "visit_slot.slot_id"]))
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    visit_id: Mapped[UUID] = mapped_column(primary_key=True)
    patient: Mapped[UUID]
    slot_id: Mapped[UUID]
    version: Mapped[int]
    purpose: Mapped[str]
    notify: Mapped[bool]
    cancelled: Mapped[bool]


class Reservation(Base):
    __tablename__ = "reservation"
    __table_args__ = (visit_key(), member_key("resource"))
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    visit_id: Mapped[UUID] = mapped_column(primary_key=True)
    resource: Mapped[UUID] = mapped_column(primary_key=True)
    starts: Mapped[datetime]
    ends: Mapped[datetime]


class VisitCommand(Base):
    __tablename__ = "visit_command"
    __table_args__ = (visit_key(),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    patient: Mapped[UUID] = mapped_column(primary_key=True)
    operation: Mapped[str] = mapped_column(primary_key=True)
    token: Mapped[UUID] = mapped_column(primary_key=True)
    fingerprint: Mapped[str]
    visit_id: Mapped[UUID]
    version: Mapped[int]


class Reminder(Base):
    __tablename__ = "reminder"
    __table_args__ = (visit_key(),)
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    visit_id: Mapped[UUID] = mapped_column(primary_key=True)
    version: Mapped[int]
    delivery_key: Mapped[UUID]
    due: Mapped[datetime]
    attempts: Mapped[int]
    state: Mapped[str]


class DeliveryReceipt(Base):
    __tablename__ = "delivery_receipt"
    delivery_key: Mapped[UUID] = mapped_column(primary_key=True)
    delivered_at: Mapped[datetime]


class Message(Base):
    __tablename__ = "message"
    __table_args__ = (
        ForeignKeyConstraint(["clinic_id", "thread"], ["care_request.clinic_id", "care_request.request_id"]),
    )
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    thread: Mapped[UUID] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    sender: Mapped[UUID]
    nonce: Mapped[UUID]
    body: Mapped[str]
    sent_at: Mapped[datetime]


class CarePlan(Base):
    __tablename__ = "care_plan"
    __table_args__ = (member_key("patient"), member_key("provider"))
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    plan_id: Mapped[UUID] = mapped_column(primary_key=True)
    patient: Mapped[UUID]
    provider: Mapped[UUID]
    patient_label: Mapped[str]
    allergies: Mapped[str | None]
    source: Mapped[str]
    goal: Mapped[str]
    medication: Mapped[str]
    due_at: Mapped[datetime]
    version: Mapped[int]
    may_sign: Mapped[bool]
    active: Mapped[bool]
    approved_at: Mapped[datetime | None]
    rationale: Mapped[str | None]


class Adherence(Base):
    __tablename__ = "adherence"
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    plan_id: Mapped[UUID] = mapped_column(primary_key=True)
    result: Mapped[str]
    recorded_at: Mapped[datetime]


class PlanPreference(Base):
    __tablename__ = "plan_preference"
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    patient: Mapped[UUID] = mapped_column(primary_key=True)
    muted: Mapped[bool]


class FollowUp(Base):
    __tablename__ = "follow_up"
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    task_id: Mapped[UUID] = mapped_column(primary_key=True)
    assignment: Mapped[UUID]
    note: Mapped[str]
    due_at: Mapped[datetime]


class Seen(Base):
    __tablename__ = "seen"
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True)
    thread: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    position: Mapped[int]


class ClinicRow:
    clinic_id: Mapped[UUID] = mapped_column(primary_key=True, sort_order=-1)


class Reviewer(ClinicRow, Base):
    __tablename__ = "reviewer"
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    privacy: Mapped[bool]
    feedback: Mapped[bool]


class Resource(ClinicRow, Base):
    __tablename__ = "resource"
    resource_id: Mapped[UUID] = mapped_column(primary_key=True)
    title: Mapped[str]
    content: Mapped[str]
    source: Mapped[str]
    language: Mapped[str]
    tag: Mapped[str | None]
    reviewed: Mapped[datetime | None]
    expires: Mapped[datetime]


class FeedChoice(ClinicRow, Base):
    __tablename__ = "feed_choice"
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    personalized: Mapped[bool]


class Submission(ClinicRow, Base):
    __tablename__ = "submission"
    receipt: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID]
    kind: Mapped[str]
    answer: Mapped[str]
    created: Mapped[datetime]


class CaseAction(ClinicRow, Base):
    __tablename__ = "case_action"
    receipt: Mapped[UUID] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[UUID]
    state: Mapped[str]
    evidence: Mapped[str]
    created: Mapped[datetime]


class Encounter(ClinicRow, Base):
    __tablename__ = "encounter"
    plan_id: Mapped[UUID] = mapped_column(primary_key=True)
    provider: Mapped[UUID]
    version: Mapped[int]
    note: Mapped[str]
    outcome: Mapped[str]
    referral: Mapped[str]
    feedback: Mapped[str]
    draft: Mapped[str]


class Setting(ClinicRow, Base):
    __tablename__ = "setting"
    version: Mapped[int]
    survey_open: Mapped[bool]


class ReportSnapshot(ClinicRow, Base):
    __tablename__ = "report_snapshot"
    report_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID]
    days: Mapped[int]
    cohort: Mapped[int | None]
    created: Mapped[datetime]


class StudySite(ClinicRow, Base):
    __tablename__ = "study_site"
    site_id: Mapped[UUID] = mapped_column(primary_key=True)
    registry_id: Mapped[str] = mapped_column("registry")
    site: Mapped[str]
    contact: Mapped[str]
    investigator: Mapped[UUID]
    protocol: Mapped[int]
    approved: Mapped[bool]
    recruiting: Mapped[bool]
    title: Mapped[str]
    sponsor: Mapped[str]
    conditions: Mapped[str]
    phase: Mapped[str]
    status: Mapped[str]
    eligibility: Mapped[str]
    source_date: Mapped[str]
    synced: Mapped[datetime]
    fingerprint: Mapped[str]


class Delegation(ClinicRow, Base):
    __tablename__ = "delegation"
    site_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor: Mapped[UUID] = mapped_column(primary_key=True)
    expires: Mapped[datetime]
    aggregate_only: Mapped[bool]


class Enrollment(ClinicRow, Base):
    __tablename__ = "enrollment"
    enrollment_id: Mapped[UUID] = mapped_column(primary_key=True)
    site_id: Mapped[UUID]
    patient: Mapped[UUID]
    version: Mapped[int]
    stage: Mapped[str]
    consent: Mapped[int | None]
    authority_version: Mapped[int | None]
    expires: Mapped[datetime | None]
    reviewed: Mapped[int | None]
    criterion: Mapped[str]
    visit: Mapped[datetime | None]


class StudyEvent(ClinicRow, Base):
    __tablename__ = "study_event"
    enrollment_id: Mapped[UUID] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    protocol: Mapped[int]
    actor: Mapped[UUID]
    action: Mapped[str]
    evidence: Mapped[str]
    created: Mapped[datetime]
    recipient: Mapped[UUID | None]
    expires: Mapped[datetime | None]


class ReviewShare(ClinicRow, Base):
    provider: Mapped[UUID]
    __tablename__ = "review_share"
    plan_id: Mapped[UUID] = mapped_column(primary_key=True)
    patient: Mapped[UUID]
    message: Mapped[str]
    expires: Mapped[datetime]
    revision: Mapped[int]


class AssistedDraft(ClinicRow, Base):
    __tablename__ = "assisted_draft"
    draft_id: Mapped[UUID] = mapped_column(primary_key=True)
    plan_id: Mapped[UUID]
    provider: Mapped[UUID]
    days: Mapped[int]
    revision: Mapped[int]
    model: Mapped[str]
    fingerprint: Mapped[str]
    snapshot: Mapped[str]
    created: Mapped[datetime]
    decision: Mapped[str | None]
    edit: Mapped[str | None]
    reviewed: Mapped[datetime | None]
