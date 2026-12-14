"""Run once after migration as the owner in an isolated synthetic database."""
from sqlalchemy import text
from healthlink.platform.db import engine

with engine().begin() as db:
    for role in ("hl_api", "hl_worker"):
        if not db.scalar(text("SELECT 1 FROM pg_roles WHERE rolname=:role"), {"role": role}):
            db.execute(text(f"CREATE ROLE {role} NOLOGIN NOINHERIT NOBYPASSRLS"))
        db.execute(text(f"GRANT USAGE ON SCHEMA healthlink TO {role}"))
    db.execute(text("GRANT SELECT ON public.alembic_version TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT, UPDATE, DELETE ON healthlink.browser_session, healthlink.challenge TO hl_api"))
    db.execute(text("""GRANT SELECT ON healthlink.organization, healthlink.principal,
        healthlink.membership, healthlink.staff_credential, healthlink.role_grant TO hl_api"""))
    db.execute(text("GRANT INSERT (clinic_id, actor, kind, proposed_by), UPDATE (approved_by, revoked_at) ON healthlink.role_grant TO hl_api"))
    db.execute(text("GRANT INSERT ON healthlink.audit_event, healthlink.outbox TO hl_api"))
    db.execute(text("GRANT SELECT, UPDATE (delivered_at) ON healthlink.outbox TO hl_worker"))
    db.execute(text("GRANT INSERT, SELECT ON healthlink.receipt TO hl_worker"))
    db.execute(text("GRANT SELECT, INSERT, UPDATE ON healthlink.patient_profile TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT ON healthlink.condition_entry TO hl_api"))
    db.execute(text("GRANT SELECT ON healthlink.staff_listing TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT, UPDATE (actor, invite_id, kind, expires_at, revoked) ON healthlink.invitation TO hl_api"))
    db.execute(text("GRANT SELECT ON healthlink.coach_skill TO hl_api"))
    db.execute(text("""GRANT SELECT, INSERT, UPDATE (status, reason, accepted_at, ended_at)
        ON healthlink.care_request TO hl_api"""))
    db.execute(text("GRANT SELECT, INSERT ON healthlink.observation TO hl_api"))
    db.execute(text("""GRANT SELECT, UPDATE (owner, acknowledged_at, resolved_at, outcome)
        ON healthlink.review_task TO hl_api"""))
    db.execute(text("GRANT INSERT (event_id, rule, due_at) ON healthlink.review_task TO hl_worker"))
    db.execute(text("GRANT SELECT ON healthlink.visit_slot TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT, UPDATE ON healthlink.visit TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT ON healthlink.message TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT ON healthlink.visit_command TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT, DELETE ON healthlink.reservation, healthlink.reminder TO hl_api"))
    db.execute(text("GRANT SELECT, UPDATE (attempts, due, state) ON healthlink.reminder TO hl_worker"))
    db.execute(text("""GRANT SELECT (clinic_id, visit_id, version, patient, slot_id, notify, cancelled)
        ON healthlink.visit TO hl_worker"""))
    db.execute(text("GRANT SELECT ON healthlink.visit_slot, healthlink.membership, healthlink.organization TO hl_worker"))
    db.execute(text("""GRANT SELECT (clinic_id, actor, kind, approved_by, seeded, revoked_at)
        ON healthlink.role_grant TO hl_worker"""))
    db.execute(text("GRANT SELECT, INSERT ON healthlink.delivery_receipt TO hl_worker"))
    db.execute(text("GRANT SELECT, UPDATE (approved_at,rationale,version) ON healthlink.care_plan TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT ON healthlink.adherence, healthlink.follow_up TO hl_api"))
    db.execute(text("GRANT SELECT, INSERT, UPDATE ON healthlink.plan_preference, healthlink.seen TO hl_api"))
