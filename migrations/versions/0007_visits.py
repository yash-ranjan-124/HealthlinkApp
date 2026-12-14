"""Clinic slots, atomic patient and staff reservations, replay and reminders."""
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("""CREATE TABLE healthlink.visit_slot (
        clinic_id uuid, slot_id uuid, staff uuid NOT NULL,
        starts timestamptz NOT NULL, ends timestamptz NOT NULL,
        PRIMARY KEY (clinic_id,slot_id), CHECK (starts < ends),
        FOREIGN KEY (clinic_id,staff) REFERENCES healthlink.membership
    )""")
    op.execute("""CREATE TABLE healthlink.visit (
        clinic_id uuid, visit_id uuid, patient uuid NOT NULL, slot_id uuid NOT NULL,
        version integer NOT NULL, purpose text NOT NULL, notify boolean NOT NULL,
        cancelled boolean NOT NULL DEFAULT false,
        PRIMARY KEY (clinic_id,visit_id),
        FOREIGN KEY (clinic_id,patient) REFERENCES healthlink.membership,
        FOREIGN KEY (clinic_id,slot_id) REFERENCES healthlink.visit_slot
    )""")
    op.execute("""CREATE TABLE healthlink.reservation (
        clinic_id uuid, visit_id uuid, resource uuid, starts timestamptz NOT NULL,
        ends timestamptz NOT NULL, PRIMARY KEY (clinic_id,visit_id,resource),
        FOREIGN KEY (clinic_id,visit_id) REFERENCES healthlink.visit,
        FOREIGN KEY (clinic_id,resource) REFERENCES healthlink.membership,
        CHECK (starts < ends),
        EXCLUDE USING gist (clinic_id WITH =, resource WITH =, tstzrange(starts,ends,'[)') WITH &&)
    )""")
    op.execute("""CREATE TABLE healthlink.visit_command (
        clinic_id uuid, patient uuid, operation text, token uuid,
        fingerprint text NOT NULL, visit_id uuid NOT NULL, version integer NOT NULL,
        PRIMARY KEY (clinic_id,patient,operation,token),
        FOREIGN KEY (clinic_id,visit_id) REFERENCES healthlink.visit
    )""")
    op.execute("""CREATE TABLE healthlink.reminder (
        clinic_id uuid, visit_id uuid, version integer NOT NULL,
        delivery_key uuid NOT NULL UNIQUE, due timestamptz NOT NULL,
        attempts integer NOT NULL DEFAULT 0, state text NOT NULL
            CHECK (state IN ('pending','sent','review','skipped')),
        PRIMARY KEY (clinic_id,visit_id), FOREIGN KEY (clinic_id,visit_id) REFERENCES healthlink.visit
    )""")
    op.execute("""CREATE TABLE healthlink.delivery_receipt (delivery_key uuid PRIMARY KEY,
        delivered_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX due_reminders ON healthlink.reminder(due) WHERE state='pending'")
    op.execute("CREATE INDEX slot_calendar ON healthlink.visit_slot(clinic_id, starts)")
    clinic = "clinic_id=nullif(current_setting('hl.clinic',true),'')::uuid"
    actor = "nullif(current_setting('hl.actor',true),'')::uuid"
    for name in ("visit_slot","visit","visit_command","reservation","reminder"):
        table = "healthlink." + name
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        predicate = clinic
        if name in ("visit","visit_command"):
            predicate += f" AND patient={actor}"
        if name in ("reservation","reminder"):
            predicate += f""" AND EXISTS (SELECT 1 FROM healthlink.visit v
                WHERE v.clinic_id={name}.clinic_id AND v.visit_id={name}.visit_id AND v.patient={actor})"""
        op.execute(f"CREATE POLICY scope ON {table} USING ({predicate}) WITH CHECK ({predicate})")
    # Only the busy interval for clinic staff is visible outside the patient's own visits.
    op.execute(f"""CREATE POLICY occupied ON healthlink.reservation FOR SELECT USING (
        {clinic} AND EXISTS (SELECT 1 FROM healthlink.staff_listing l
            WHERE l.clinic_id=reservation.clinic_id AND l.actor=reservation.resource))""")
    op.execute("CREATE POLICY reminder_read ON healthlink.visit FOR SELECT USING (current_user='hl_worker')")
    op.execute("""CREATE POLICY dispatch ON healthlink.reminder
        USING (current_user='hl_worker') WITH CHECK (current_user='hl_worker')""")
    op.execute("ALTER TABLE healthlink.outbox DROP CONSTRAINT outbox_kind_check")
    op.execute("""ALTER TABLE healthlink.outbox ADD CONSTRAINT outbox_kind_check CHECK (kind IN (
        'grant.proposed','grant.approved','grant.revoked','profile.updated','condition.added',
        'invitation.created','invitation.revoked','care.requested','care.accepted',
        'care.declined','care.withdrawn','care.ended','reading.shared','reading.private',
        'review.acknowledged','review.resolved','visit.booked','visit.moved','visit.cancelled'))""")


def downgrade():
    for name in ("delivery_receipt","reminder","visit_command","reservation","visit","visit_slot"):
        op.execute(f"DROP TABLE healthlink.{name}")
