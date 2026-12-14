"""Product and operations with per-clinic and reviewer boundaries."""
from alembic import op

revision = "0010"
down_revision = "0009"

tables = {
    "reviewer": """actor uuid, privacy boolean NOT NULL DEFAULT false, feedback boolean NOT NULL DEFAULT false,
        PRIMARY KEY(clinic_id,actor), FOREIGN KEY(clinic_id,actor) REFERENCES healthlink.membership""",
    "resource": """resource_id uuid, title text NOT NULL, content text NOT NULL, source text NOT NULL,
        language text NOT NULL, tag text, reviewed timestamptz, expires timestamptz NOT NULL,
        PRIMARY KEY(clinic_id,resource_id)""",
    "feed_choice": "actor uuid, personalized boolean NOT NULL, PRIMARY KEY(clinic_id,actor)",
    "submission": """receipt uuid, actor uuid NOT NULL, kind text NOT NULL CHECK(kind IN ('survey-v1','feedback','privacy')),
        answer text NOT NULL, created timestamptz NOT NULL, PRIMARY KEY(clinic_id,receipt),
        FOREIGN KEY(clinic_id,actor) REFERENCES healthlink.membership""",
    "case_action": """receipt uuid, version int, owner uuid NOT NULL, state text NOT NULL
        CHECK(state IN ('assigned','escalated','resolved')), evidence text NOT NULL, created timestamptz NOT NULL,
        PRIMARY KEY(clinic_id,receipt,version), FOREIGN KEY(clinic_id,receipt) REFERENCES healthlink.submission""",
    "encounter": """plan_id uuid, provider uuid NOT NULL, version int NOT NULL, note text NOT NULL,
        outcome text NOT NULL, referral text NOT NULL, feedback text NOT NULL, draft text NOT NULL,
        PRIMARY KEY(clinic_id,plan_id), FOREIGN KEY(clinic_id,plan_id) REFERENCES healthlink.care_plan""",
    "setting": "PRIMARY KEY(clinic_id), version int NOT NULL, survey_open boolean NOT NULL",
    "report_snapshot": """report_id uuid, actor uuid NOT NULL, days int NOT NULL, cohort int,
        created timestamptz NOT NULL, PRIMARY KEY(clinic_id,report_id), CHECK(cohort>=5)""",
}


def upgrade():
    tenant = "nullif(current_setting('hl.clinic',true),'')::uuid"
    actor = "nullif(current_setting('hl.actor',true),'')::uuid"
    own = f"actor={actor}"
    reviewer = f"SELECT FROM healthlink.reviewer WHERE clinic_id={tenant} AND actor={actor}"
    policies = {
        "reviewer": own,
        "resource": "reviewed <= now() AND expires > now()",
        "feed_choice": own,
        "submission": f"""{own} OR (kind='privacy' AND EXISTS({reviewer} AND privacy))
            OR (kind='feedback' AND EXISTS({reviewer} AND feedback))""",
        "case_action": f"EXISTS({reviewer} AND privacy)",
        "encounter": f"""provider={actor} AND EXISTS(SELECT FROM healthlink.care_plan p
            WHERE p.clinic_id={tenant} AND p.plan_id=encounter.plan_id AND p.provider={actor} AND p.active)""",
        "setting": "true",
        "report_snapshot": own,
    }
    for name, fields in tables.items():
        table = "healthlink." + name
        op.execute(f"CREATE TABLE {table} (clinic_id uuid NOT NULL REFERENCES healthlink.organization, {fields})")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        read = policies[name]
        write = own if name == "submission" else read
        op.execute(f"""CREATE POLICY scope ON {table} USING (clinic_id={tenant} AND ({read}))
            WITH CHECK (clinic_id={tenant} AND ({write}))""")
    op.execute("""CREATE UNIQUE INDEX survey_once ON healthlink.submission(clinic_id,actor)
        WHERE kind='survey-v1'""")
    op.execute("""CREATE VIEW healthlink.queue_age WITH (security_barrier=true) AS
        SELECT min(o.created_at) AS oldest FROM healthlink.outbox o
        JOIN healthlink.audit_event a ON a.request_id=o.event_id
        WHERE o.delivered_at IS NULL AND a.clinic_id=nullif(current_setting('hl.clinic',true),'')::uuid""")
    # Expose only a restricted audit projection. Keep the ledger insert-only for hl_api.
    op.execute("""CREATE VIEW healthlink.audit_summary WITH (security_barrier=true) AS
        SELECT action, allowed, occurred_at FROM healthlink.audit_event
        WHERE clinic_id=nullif(current_setting('hl.clinic',true),'')::uuid""")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended','reading.shared','reading.private',
        'review.acknowledged','review.resolved','visit.booked','visit.moved','visit.cancelled','message.sent','care.approved','care.reported','care.muted','care.followup','care.seen','care.submitted','care.decision','care.encounter','care.preference','operations.setting','operations.report'))""")


def downgrade():
    op.execute("DROP VIEW healthlink.queue_age")
    op.execute("DROP VIEW healthlink.audit_summary")
    for name in reversed(tables):
        op.execute(f"DROP TABLE healthlink.{name}")
