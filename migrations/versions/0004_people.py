"""Patient-owned profiles, condition history, staff listings and invitations."""
from alembic import op

revision = "0004"
down_revision = "0003"
base_events = "'grant.proposed','grant.approved','grant.revoked'"
events = base_events + ",'profile.updated','condition.added','invitation.created','invitation.revoked'"


def event_policy(kinds):
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute(f"ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN ({kinds}))")


def upgrade():
    event_policy(events)
    tables = {
        "patient_profile": """display_name text NOT NULL, language text NOT NULL,
            version integer NOT NULL CHECK (version > 0), PRIMARY KEY (clinic_id, actor)""",
        "condition_entry": """entry_id uuid NOT NULL, label text NOT NULL, effective date NOT NULL,
            source text NOT NULL DEFAULT 'Self-reported', PRIMARY KEY (clinic_id, actor, entry_id)""",
        "staff_listing": """display_name text NOT NULL, specialty text NOT NULL,
            available boolean NOT NULL, PRIMARY KEY (clinic_id, actor)""",
        "invitation": """invite_id uuid NOT NULL, email text NOT NULL, kind text NOT NULL
            CHECK (kind IN ('coach','provider','research')), expires_at timestamptz NOT NULL,
            revoked boolean NOT NULL DEFAULT false, PRIMARY KEY (clinic_id, invite_id),
            UNIQUE (clinic_id, email)""",
    }
    for name, columns in tables.items():
        full = "healthlink." + name
        op.execute(f"""CREATE TABLE {full} (clinic_id uuid NOT NULL, actor uuid NOT NULL,
            {columns}, FOREIGN KEY (clinic_id,actor) REFERENCES healthlink.membership)""")
        predicate = "clinic_id = nullif(current_setting('hl.clinic',true),'')::uuid"
        if name in ("patient_profile", "condition_entry"):
            predicate += " AND actor = nullif(current_setting('hl.actor',true),'')::uuid"
        op.execute(f"ALTER TABLE {full} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {full} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY scope ON {full} USING ({predicate}) WITH CHECK ({predicate})")


def downgrade():
    # Keep event kinds readable until the matching outbox is retired.
    if not op.get_bind().exec_driver_sql("SELECT EXISTS (SELECT 1 FROM healthlink.outbox WHERE left(kind,6) <> 'grant.')").scalar():
        event_policy(base_events)
    for name in ("invitation", "staff_listing", "condition_entry", "patient_profile"):
        op.execute(f"DROP TABLE healthlink.{name}")
