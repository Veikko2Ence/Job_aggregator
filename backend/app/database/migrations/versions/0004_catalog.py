"""Publication date and schedule supplied by the vacancy source."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"

def upgrade():
    op.add_column("vacancies", sa.Column("published_at", sa.Date()))
    op.add_column("vacancies", sa.Column("schedule", sa.String(120)))

def downgrade():
    op.drop_column("vacancies", "schedule")
    op.drop_column("vacancies", "published_at")
