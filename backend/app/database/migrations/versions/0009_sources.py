"""Public JSON sources and import history."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import BIGINT

revision = "0009"
down_revision = "0008"


def upgrade():
    op.add_column("Parsable_job", sa.Column("config", sa.JSON()))
    op.execute("""UPDATE Parsable_job SET config=JSON_OBJECT('template','trudvsem',
        'endpoint','https://opendata.trudvsem.ru/api/v1/vacancies?offset=0&limit=20')
        WHERE url='https://opendata.trudvsem.ru'""")
    op.create_table(
        "collection_runs",
        sa.Column("id", BIGINT(unsigned=True), primary_key=True),
        sa.Column("source_id", BIGINT(unsigned=True), sa.ForeignKey("Parsable_job.id"), nullable=False),
        sa.Column("started_at", sa.DateTime, nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("created", sa.Integer, nullable=False),
        sa.Column("updated", sa.Integer, nullable=False),
        sa.Column("skipped", sa.Integer, nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
    )


def downgrade():
    op.drop_table("collection_runs")
    op.drop_column("Parsable_job", "config")
