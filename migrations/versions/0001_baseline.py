"""Reserve the application schema. No legacy data is imported."""
from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    op.execute("CREATE SCHEMA healthlink")


def downgrade():
    op.execute("DROP SCHEMA healthlink RESTRICT")
