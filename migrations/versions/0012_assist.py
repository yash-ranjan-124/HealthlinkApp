"""Explicit temporary sharing and clinician-only draft history."""
from alembic import op

revision = "0012"
down_revision = "0011"


def upgrade():
    op.execute("""CREATE TABLE healthlink.review_share (
        clinic_id uuid, plan_id uuid, patient uuid NOT NULL, provider uuid NOT NULL, message text NOT NULL,
        expires timestamptz NOT NULL, revision integer NOT NULL,
        PRIMARY KEY(clinic_id,plan_id), FOREIGN KEY(clinic_id,plan_id) REFERENCES healthlink.care_plan)""")
    op.execute("""CREATE TABLE healthlink.assisted_draft (
        clinic_id uuid, draft_id uuid, plan_id uuid NOT NULL, provider uuid NOT NULL,
        days integer NOT NULL CHECK(days IN (7,30)), revision integer NOT NULL,
        model text NOT NULL, fingerprint text NOT NULL, snapshot text NOT NULL,
        created timestamptz NOT NULL, decision text CHECK(decision IN ('approved','rejected')),
        edit text, reviewed timestamptz, PRIMARY KEY(clinic_id,draft_id),
        FOREIGN KEY(clinic_id,plan_id) REFERENCES healthlink.review_share)""")
    actor = "nullif(current_setting('hl.actor',true),'')::uuid"
    tenant = "nullif(current_setting('hl.clinic',true),'')::uuid"
    for name in ("review_share", "assisted_draft"):
        op.execute(f"ALTER TABLE healthlink.{name} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE healthlink.{name} FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY sharing ON healthlink.review_share USING (
        clinic_id={tenant} AND patient={actor}) WITH CHECK (clinic_id={tenant} AND patient={actor}
        AND EXISTS(SELECT FROM healthlink.care_plan p WHERE p.clinic_id={tenant}
        AND p.plan_id=review_share.plan_id AND p.patient={actor} AND p.active AND p.approved_at IS NOT NULL))""")
    op.execute(f"""CREATE POLICY reviewing ON healthlink.review_share FOR SELECT USING (
        clinic_id={tenant} AND expires>now() AND EXISTS(SELECT FROM healthlink.care_plan p
        WHERE p.clinic_id={tenant} AND p.plan_id=review_share.plan_id AND p.patient=review_share.patient AND p.provider=review_share.provider
        AND p.provider={actor} AND p.active AND p.approved_at IS NOT NULL))""")
    op.execute(f"""CREATE POLICY shared_review ON healthlink.observation FOR SELECT USING (
        clinic_id={tenant} AND observed_at>=date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' - interval '29 days'
        AND EXISTS(SELECT FROM healthlink.review_share s WHERE s.clinic_id={tenant}
        AND s.patient=observation.patient AND s.expires>now()))""")
    op.execute(f"""CREATE POLICY own_draft ON healthlink.assisted_draft USING (
        clinic_id={tenant} AND provider={actor} AND EXISTS(SELECT FROM healthlink.review_share s
        WHERE s.clinic_id={tenant} AND s.plan_id=assisted_draft.plan_id
        AND s.revision=assisted_draft.revision AND s.expires>now()))""")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended','reading.shared','reading.private',
        'review.acknowledged','review.resolved','visit.booked','visit.moved','visit.cancelled','message.sent','care.approved','care.reported','care.muted','care.followup','care.seen','care.submitted','care.decision','care.encounter','care.preference','operations.setting','operations.report','research.interest','research.transition','care.shared','care.drafted','care.reviewed'))""")


def downgrade():
    op.execute("DROP POLICY shared_review ON healthlink.observation")
    op.execute("DROP TABLE healthlink.assisted_draft")
    op.execute("DROP TABLE healthlink.review_share")
