"""Only current participants can read or append to assignment threads."""
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade():
    op.execute("""CREATE TABLE healthlink.message (
        clinic_id uuid, thread uuid, position integer CHECK(position > 0),
        sender uuid NOT NULL, nonce uuid NOT NULL,
        body text NOT NULL CHECK(length(trim(body)) BETWEEN 1 AND 2000),
        sent_at timestamptz NOT NULL,
        PRIMARY KEY (clinic_id, thread, position),
        FOREIGN KEY (clinic_id, thread) REFERENCES healthlink.care_request,
        UNIQUE (clinic_id, thread, sender, nonce))""")
    op.execute("ALTER TABLE healthlink.message ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE healthlink.message FORCE ROW LEVEL SECURITY")
    # care_request RLS restricts the subquery to this actor and tenant.
    op.execute("""CREATE POLICY participant ON healthlink.message USING (
        EXISTS (SELECT FROM healthlink.care_request r WHERE r.clinic_id=message.clinic_id
            AND r.request_id=message.thread AND r.status='accepted'))
        WITH CHECK (sender=nullif(current_setting('hl.actor',true),'')::uuid AND
        EXISTS (SELECT FROM healthlink.care_request r WHERE r.clinic_id=message.clinic_id
            AND r.request_id=message.thread AND r.status='accepted'))""")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended','reading.shared','reading.private',
        'review.acknowledged','review.resolved','visit.booked','visit.moved','visit.cancelled','message.sent'))""")


def downgrade():
    # Preserve compatibility with already queued events.
    op.execute("DROP TABLE healthlink.message")
