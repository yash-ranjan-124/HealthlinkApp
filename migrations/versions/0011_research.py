"""Site-specific synthetic research tracking."""
from alembic import op

revision = "0011"
down_revision = "0010"

tables = {
    "study_site": """site_id uuid, registry text NOT NULL, site text NOT NULL, contact text NOT NULL,
        investigator uuid NOT NULL, protocol integer NOT NULL CHECK(protocol>0), approved boolean NOT NULL,
        recruiting boolean NOT NULL, title text NOT NULL, sponsor text NOT NULL, conditions text NOT NULL,
        phase text NOT NULL, status text NOT NULL, eligibility text NOT NULL, source_date text NOT NULL,
        synced timestamptz NOT NULL, fingerprint text NOT NULL, PRIMARY KEY(clinic_id,site_id),
        FOREIGN KEY(clinic_id,investigator) REFERENCES healthlink.membership""",
    "delegation": """site_id uuid, actor uuid, expires timestamptz NOT NULL, aggregate_only boolean NOT NULL,
        PRIMARY KEY(clinic_id,site_id,actor), FOREIGN KEY(clinic_id,site_id) REFERENCES healthlink.study_site,
        FOREIGN KEY(clinic_id,actor) REFERENCES healthlink.membership""",
    "enrollment": """enrollment_id uuid, site_id uuid NOT NULL, patient uuid NOT NULL, version int NOT NULL,
        stage text NOT NULL CHECK(stage IN ('interest','enrolled','active','completed','withdrawn','discontinued')),
        consent int, authority_version int, expires timestamptz, reviewed int,
        criterion text NOT NULL CHECK(criterion IN ('unknown','met','unmet')), visit timestamptz,
        PRIMARY KEY(clinic_id,enrollment_id), UNIQUE(clinic_id,site_id,patient),
        FOREIGN KEY(clinic_id,site_id) REFERENCES healthlink.study_site,
        FOREIGN KEY(clinic_id,patient) REFERENCES healthlink.membership""",
    "study_event": """enrollment_id uuid, version int, protocol int NOT NULL, actor uuid NOT NULL,
        action text NOT NULL, evidence text NOT NULL, created timestamptz NOT NULL, recipient uuid, expires timestamptz,
        PRIMARY KEY(clinic_id,enrollment_id,version),
        FOREIGN KEY(clinic_id,enrollment_id) REFERENCES healthlink.enrollment""",
}


def upgrade():
    tenant = "nullif(current_setting('hl.clinic',true),'')::uuid"
    actor = "nullif(current_setting('hl.actor',true),'')::uuid"
    predicates = {
        "study_site": "true",
        "delegation": f"actor={actor}",
        "enrollment": f"""patient={actor} OR EXISTS (SELECT FROM healthlink.delegation d
            WHERE d.clinic_id=enrollment.clinic_id AND d.site_id=enrollment.site_id AND d.actor={actor}
            AND NOT d.aggregate_only AND d.expires>now())""",
        "study_event": """EXISTS (SELECT FROM healthlink.enrollment e WHERE e.clinic_id=study_event.clinic_id
            AND e.enrollment_id=study_event.enrollment_id)""",
    }
    for name, fields in tables.items():
        table = "healthlink." + name
        op.execute(f"CREATE TABLE {table} (clinic_id uuid NOT NULL REFERENCES healthlink.organization, {fields})")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY scope ON {table} USING (clinic_id={tenant} AND ({predicates[name]}))")
    # Only the aggregate view owner may count other participants. Suppress small groups.
    op.execute(f"""CREATE VIEW healthlink.study_totals WITH (security_barrier=true) AS
        SELECT d.site_id, CASE WHEN count(e.enrollment_id)>=5 THEN count(e.enrollment_id) END AS total
        FROM healthlink.delegation d JOIN healthlink.study_site s USING (clinic_id,site_id)
        LEFT JOIN healthlink.enrollment e ON e.clinic_id=s.clinic_id AND e.site_id=s.site_id
            AND e.stage IN ('active','enrolled') AND e.consent=s.protocol AND e.authority_version=s.protocol
            AND e.reviewed=s.protocol AND e.criterion='met' AND e.expires>now()
        WHERE d.clinic_id={tenant} AND d.actor={actor} AND d.expires>now() AND d.aggregate_only
            AND s.approved GROUP BY d.site_id""")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended','reading.shared','reading.private',
        'review.acknowledged','review.resolved','visit.booked','visit.moved','visit.cancelled','message.sent','care.approved','care.reported','care.muted','care.followup','care.seen','care.submitted','care.decision','care.encounter','care.preference','operations.setting','operations.report','research.interest','research.transition'))""")


def downgrade():
    op.execute("DROP VIEW healthlink.study_totals")
    for name in reversed(tables):
        op.execute(f"DROP TABLE healthlink.{name}")
