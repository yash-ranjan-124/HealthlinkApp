"""Short-lived, single-use login challenges and revocable browser sessions."""
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.execute("""
        CREATE TABLE healthlink.challenge (
            digest text PRIMARY KEY,
            expires_at timestamptz NOT NULL DEFAULT now() + interval '5 minutes'
        )
    """)
    op.execute("""
        CREATE TABLE healthlink.browser_session (
            digest text PRIMARY KEY,
            issuer text NOT NULL,
            subject text NOT NULL,
            staff boolean NOT NULL,
            expires_at timestamptz NOT NULL,
            touched_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX session_identity ON healthlink.browser_session (issuer, subject)")
    op.execute("CREATE INDEX session_expiry ON healthlink.browser_session (expires_at)")
    op.execute("CREATE INDEX challenge_expiry ON healthlink.challenge (expires_at)")


def downgrade():
    op.execute("DROP TABLE healthlink.browser_session")
    op.execute("DROP TABLE healthlink.challenge")
