"""Synthetic proposals each represent one scheduled occurrence."""
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade():
    op.execute("ALTER TABLE healthlink.browser_session ADD auth_time bigint")
    op.execute("""CREATE TABLE healthlink.care_plan (
        clinic_id uuid, plan_id uuid, patient uuid NOT NULL, provider uuid NOT NULL,
        patient_label text NOT NULL, allergies text, source text NOT NULL, goal text NOT NULL,
        medication text NOT NULL, due_at timestamptz NOT NULL, version integer NOT NULL DEFAULT 1,
        may_sign boolean NOT NULL DEFAULT false, active boolean NOT NULL DEFAULT true,
        approved_at timestamptz, rationale text,
        PRIMARY KEY(clinic_id,plan_id), CHECK(patient<>provider),
        CHECK((approved_at IS NULL)=(rationale IS NULL)),
        FOREIGN KEY(clinic_id,patient) REFERENCES healthlink.membership,
        FOREIGN KEY(clinic_id,provider) REFERENCES healthlink.membership)""")
    op.execute("""CREATE TABLE healthlink.adherence (
        clinic_id uuid, plan_id uuid, result text NOT NULL CHECK(result IN ('taken','skipped')),
        recorded_at timestamptz NOT NULL, PRIMARY KEY(clinic_id,plan_id),
        FOREIGN KEY(clinic_id,plan_id) REFERENCES healthlink.care_plan)""")
    op.execute("""CREATE TABLE healthlink.plan_preference (
        clinic_id uuid, patient uuid, muted boolean NOT NULL, PRIMARY KEY(clinic_id,patient),
        FOREIGN KEY(clinic_id,patient) REFERENCES healthlink.membership)""")
    op.execute("""CREATE TABLE healthlink.follow_up (
        clinic_id uuid, task_id uuid, assignment uuid NOT NULL, note text NOT NULL,
        due_at timestamptz NOT NULL, PRIMARY KEY(clinic_id,task_id),
        FOREIGN KEY(clinic_id,assignment) REFERENCES healthlink.care_request)""")
    op.execute("""CREATE TABLE healthlink.seen (
        clinic_id uuid, thread uuid, actor uuid, position integer NOT NULL,
        PRIMARY KEY(clinic_id,thread,actor),
        FOREIGN KEY(clinic_id,thread,position) REFERENCES healthlink.message)""")
    actor = "nullif(current_setting('hl.actor',true),'')::uuid"
    tenant = "nullif(current_setting('hl.clinic',true),'')::uuid"
    assigned = f"""EXISTS (SELECT FROM healthlink.care_request r WHERE r.clinic_id=care_plan.clinic_id
        AND r.patient=care_plan.patient AND r.status='accepted' AND r.coach={actor})"""
    own = f"""EXISTS (SELECT FROM healthlink.care_plan p WHERE p.clinic_id=adherence.clinic_id
        AND p.plan_id=adherence.plan_id AND p.approved_at IS NOT NULL AND p.patient={actor})"""
    follow = """EXISTS (SELECT FROM healthlink.care_request r WHERE r.clinic_id=follow_up.clinic_id
        AND r.request_id=follow_up.assignment AND r.status='accepted'"""
    policies = {
        "care_plan": (f"active AND (provider={actor} OR (approved_at IS NOT NULL AND (patient={actor} OR {assigned})))",
                      f"active AND may_sign AND provider={actor} AND approved_at IS NULL",
                      f"active AND may_sign AND provider={actor} AND approved_at IS NOT NULL"),
        "adherence": ("""EXISTS (SELECT FROM healthlink.care_plan p WHERE p.clinic_id=adherence.clinic_id
            AND p.plan_id=adherence.plan_id AND p.approved_at IS NOT NULL)""", own, own),
        "plan_preference": (f"patient={actor}",)*3,
        "follow_up": (follow + ")", follow + f" AND r.coach={actor})", follow + f" AND r.coach={actor})"),
        "seen": (f"actor={actor} AND EXISTS (SELECT FROM healthlink.care_request r WHERE r.clinic_id=seen.clinic_id AND r.request_id=seen.thread AND r.status='accepted')",)*3,
    }
    for name, (read, change, check) in policies.items():
        table = "healthlink." + name
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY reading ON {table} FOR SELECT USING (clinic_id={tenant} AND ({read}))")
        op.execute(f"""CREATE POLICY changing ON {table} FOR UPDATE USING (clinic_id={tenant} AND ({change}))
            WITH CHECK (clinic_id={tenant} AND ({check}))""")
        op.execute(f"CREATE POLICY adding ON {table} FOR INSERT WITH CHECK (clinic_id={tenant} AND ({check}))")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended','reading.shared','reading.private',
        'review.acknowledged','review.resolved','visit.booked','visit.moved','visit.cancelled','message.sent','care.approved','care.reported','care.muted','care.followup','care.seen'))""")


def downgrade():
    for name in ("seen", "follow_up", "plan_preference", "adherence", "care_plan"):
        op.execute(f"DROP TABLE healthlink.{name}")
    op.execute("ALTER TABLE healthlink.browser_session DROP COLUMN auth_time")
