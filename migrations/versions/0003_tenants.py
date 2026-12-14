"""Clinic scope, dual approval, access ledger and transactional delivery."""
from alembic import op

revision = "0003"
down_revision = "0002"
tenant = "nullif(current_setting('hl.clinic', true), '')::uuid"


def upgrade():
    tables = {
        "organization": "clinic_id uuid PRIMARY KEY, active boolean NOT NULL DEFAULT true",
        "principal": """actor uuid PRIMARY KEY, issuer text NOT NULL, subject text NOT NULL,
            active boolean NOT NULL DEFAULT true, UNIQUE (issuer, subject)""",
        "membership": """clinic_id uuid REFERENCES healthlink.organization, actor uuid REFERENCES healthlink.principal,
            active boolean NOT NULL DEFAULT true, PRIMARY KEY (clinic_id, actor)""",
        "staff_credential": """clinic_id uuid, actor uuid, valid_until timestamptz NOT NULL,
            PRIMARY KEY (clinic_id, actor),
            FOREIGN KEY (clinic_id, actor) REFERENCES healthlink.membership""",
        "role_grant": """clinic_id uuid, actor uuid, kind text CHECK (kind IN ('patient','coach','provider','admin','research')),
            seeded boolean NOT NULL DEFAULT false, proposed_by uuid, approved_by uuid, revoked_at timestamptz,
            PRIMARY KEY (clinic_id, actor, kind),
            FOREIGN KEY (clinic_id, actor) REFERENCES healthlink.membership,
            FOREIGN KEY (clinic_id, proposed_by) REFERENCES healthlink.membership,
            FOREIGN KEY (clinic_id, approved_by) REFERENCES healthlink.membership,
            CHECK (actor <> proposed_by AND actor <> approved_by AND approved_by <> proposed_by),
            CHECK ((seeded AND proposed_by IS NULL AND approved_by IS NULL) OR (NOT seeded AND proposed_by IS NOT NULL))""",
        "audit_event": """request_id uuid PRIMARY KEY, clinic_id uuid NOT NULL, actor uuid,
            reference uuid NOT NULL, action text NOT NULL, purpose text NOT NULL,
            allowed boolean NOT NULL, occurred_at timestamptz NOT NULL DEFAULT clock_timestamp()""",
        "outbox": """event_id uuid PRIMARY KEY REFERENCES healthlink.audit_event(request_id),
            kind text NOT NULL CHECK (kind IN ('grant.proposed','grant.approved','grant.revoked')),
            created_at timestamptz NOT NULL DEFAULT now(), delivered_at timestamptz""",
        "receipt": """event_id uuid PRIMARY KEY REFERENCES healthlink.outbox,
            received_at timestamptz NOT NULL DEFAULT now()""",
    }
    for name, columns in tables.items():
        op.execute(f"CREATE TABLE healthlink.{name} ({columns})")
    for name in ("organization", "membership", "staff_credential", "role_grant", "audit_event"):
        table = "healthlink." + name
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY scope ON {table} USING (clinic_id = {tenant}) WITH CHECK (clinic_id = {tenant})")
    op.execute("""CREATE POLICY own_identity ON healthlink.principal
        USING (issuer = current_setting('hl.issuer', true)
           AND subject = current_setting('hl.subject', true))""")
    op.execute("ALTER TABLE healthlink.principal ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE healthlink.principal FORCE ROW LEVEL SECURITY")
    op.execute("CREATE INDEX pending_events ON healthlink.outbox (created_at) WHERE delivered_at IS NULL")
    op.execute("CREATE INDEX clinic_history ON healthlink.audit_event (clinic_id, occurred_at)")


def downgrade():
    for name in ("receipt", "outbox", "audit_event", "role_grant", "staff_credential",
                 "membership", "principal", "organization"):
        op.execute(f"DROP TABLE healthlink.{name}")
