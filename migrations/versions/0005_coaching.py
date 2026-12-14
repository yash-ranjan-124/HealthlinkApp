"""A request becomes an assignment only while its status is accepted."""
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.execute("""CREATE TABLE healthlink.coach_skill (
        clinic_id uuid, coach uuid, skill text, approved boolean NOT NULL DEFAULT false,
        PRIMARY KEY (clinic_id, coach, skill),
        FOREIGN KEY (clinic_id, coach) REFERENCES healthlink.membership
    )""")
    op.execute("""CREATE TABLE healthlink.care_request (
        clinic_id uuid, request_id uuid, patient uuid NOT NULL, coach uuid NOT NULL,
        condition_id uuid NOT NULL, skill text NOT NULL,
        status text NOT NULL CHECK (status IN ('pending','accepted','declined','withdrawn','ended')),
        reason text, created_at timestamptz NOT NULL DEFAULT now(),
        accepted_at timestamptz, ended_at timestamptz,
        PRIMARY KEY (clinic_id, request_id), CHECK (patient <> coach),
        FOREIGN KEY (clinic_id, patient, condition_id) REFERENCES healthlink.condition_entry,
        FOREIGN KEY (clinic_id, coach, skill) REFERENCES healthlink.coach_skill
    )""")
    op.execute("""CREATE UNIQUE INDEX open_care_request ON healthlink.care_request
        (clinic_id, patient, coach) WHERE status IN ('pending','accepted')""")
    op.execute("""CREATE INDEX coach_roster ON healthlink.care_request
        (clinic_id, coach, status, request_id)""")
    tenant = "nullif(current_setting('hl.clinic',true),'')::uuid"
    actor = "nullif(current_setting('hl.actor',true),'')::uuid"
    for table in ("coach_skill", "care_request"):
        name = "healthlink." + table
        predicate = f"clinic_id = {tenant}"
        if table == "care_request":
            predicate += f" AND {actor} IN (patient, coach)"
        op.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {name} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY scope ON {name} USING ({predicate}) WITH CHECK ({predicate})")
    for table in ("patient_profile", "condition_entry"):
        entry = "AND r.condition_id = condition_entry.entry_id" if table == "condition_entry" else ""
        op.execute(f"""CREATE POLICY assigned_read ON healthlink.{table} FOR SELECT USING (
            clinic_id = {tenant} AND EXISTS (
                SELECT 1 FROM healthlink.care_request r
                JOIN healthlink.membership m ON m.clinic_id=r.clinic_id AND m.actor=r.coach
                JOIN healthlink.staff_credential c ON c.clinic_id=r.clinic_id AND c.actor=r.coach
                JOIN healthlink.role_grant g ON g.clinic_id=r.clinic_id AND g.actor=r.coach
                WHERE r.clinic_id = {table}.clinic_id AND r.patient = {table}.actor
                AND m.active AND c.valid_until > now() AND g.kind='coach'
                AND g.revoked_at IS NULL AND (g.seeded OR g.approved_by IS NOT NULL)
                AND r.coach = {actor} AND r.status = 'accepted' {entry}
            ))""")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended'))""")


def downgrade():
    for table in ("patient_profile", "condition_entry"):
        op.execute(f"DROP POLICY assigned_read ON healthlink.{table}")
    op.execute("DROP TABLE healthlink.care_request")
    op.execute("DROP TABLE healthlink.coach_skill")
    # Old outbox entries must remain readable on rollback.
