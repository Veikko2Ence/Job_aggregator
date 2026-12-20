"""Store the desired position and keywords alongside existing profile data."""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade():
    op.add_column("profiles", sa.Column("desired_position", sa.String(255)))
    op.add_column("profiles", sa.Column("keywords", sa.String(500)))


def downgrade():
    op.drop_column("profiles", "keywords")
    op.drop_column("profiles", "desired_position")
