"""Patient readings, append-only corrections and assignment-scoped reviews."""
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade():
    op.execute("""CREATE TABLE healthlink.observation (
        clinic_id uuid NOT NULL, patient uuid NOT NULL, reading_id uuid NOT NULL,
        event_id uuid NOT NULL, assignment uuid, replaces uuid, metric text NOT NULL,
        value double precision NOT NULL CHECK (value > 0 AND value < 'Infinity'),
        unit text NOT NULL, source text NOT NULL CHECK (source IN ('manual','device')),
        observed_at timestamptz NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (clinic_id,patient,reading_id), UNIQUE (event_id),
        UNIQUE (clinic_id,patient,replaces),
        FOREIGN KEY (clinic_id,patient) REFERENCES healthlink.membership,
        FOREIGN KEY (clinic_id,assignment) REFERENCES healthlink.care_request,
        FOREIGN KEY (clinic_id,patient,replaces) REFERENCES healthlink.observation,
        CHECK ((metric='weight' AND unit='kg') OR (metric='pulse' AND unit='bpm'))
    )""")
    op.execute("""CREATE UNIQUE INDEX original_measurement ON healthlink.observation
        (clinic_id, patient, metric, observed_at) WHERE replaces IS NULL""")
    op.execute("""CREATE INDEX reading_window ON healthlink.observation
        (clinic_id, patient, observed_at DESC)""")
    op.execute("""CREATE TABLE healthlink.review_task (
        event_id uuid PRIMARY KEY REFERENCES healthlink.observation(event_id),
        rule text NOT NULL, due_at timestamptz NOT NULL, acknowledged_at timestamptz,
        owner uuid, resolved_at timestamptz, outcome text,
        CHECK ((acknowledged_at IS NULL) = (owner IS NULL)),
        CHECK (resolved_at IS NULL OR acknowledged_at IS NOT NULL)
    )""")
    tenant = "nullif(current_setting('hl.clinic',true),'')::uuid"
    actor = "nullif(current_setting('hl.actor',true),'')::uuid"
    for name in ("observation", "review_task"):
        op.execute(f"ALTER TABLE healthlink.{name} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE healthlink.{name} FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY own_reading ON healthlink.observation
        USING (clinic_id={tenant} AND patient={actor})
        WITH CHECK (clinic_id={tenant} AND patient={actor})""")
    op.execute(f"""CREATE POLICY assigned_read ON healthlink.observation FOR SELECT USING (
        clinic_id={tenant} AND EXISTS (
            SELECT 1 FROM healthlink.care_request r
            WHERE r.clinic_id=observation.clinic_id AND r.patient=observation.patient
              AND r.request_id=observation.assignment AND r.coach={actor} AND r.status='accepted'
        ))""")
    op.execute("""CREATE POLICY task_access ON healthlink.review_task FOR SELECT
        USING (EXISTS (SELECT 1 FROM healthlink.observation o WHERE o.event_id=review_task.event_id))""")
    op.execute("""CREATE POLICY task_change ON healthlink.review_task FOR UPDATE
        USING (EXISTS (SELECT 1 FROM healthlink.observation o WHERE o.event_id=review_task.event_id))
        WITH CHECK (EXISTS (SELECT 1 FROM healthlink.observation o WHERE o.event_id=review_task.event_id))""")
    op.execute("""CREATE POLICY worker_enqueue ON healthlink.review_task FOR INSERT
        WITH CHECK (current_user='hl_worker' AND owner IS NULL AND resolved_at IS NULL)""")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended','reading.shared','reading.private',
        'review.acknowledged','review.resolved'))""")


def downgrade():
    op.execute("DROP TABLE healthlink.review_task")
    op.execute("DROP TABLE healthlink.observation")
    # Preserve previously committed ledger events.
