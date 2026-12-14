"""Server sessions and stable external vacancy identifiers."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import BIGINT

revision = "0002"
down_revision = "0001"

def upgrade():
    op.create_table("sessions", sa.Column("digest", sa.CHAR(64), primary_key=True),
        sa.Column("user_id", BIGINT(unsigned=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False, index=True))
    op.add_column("vacancies", sa.Column("hh_id", sa.String(64)))
    op.create_unique_constraint("uq_vacancies_hh_id", "vacancies", ["hh_id"])
    op.add_column("vacancies", sa.Column("source_url", sa.String(1000)))
    op.execute("INSERT IGNORE INTO roles (name) VALUES ('applicant'), ('admin')")
    op.execute("INSERT INTO Parsable_job (name,url,active,created) SELECT 'hh.ru','https://api.hh.ru',1,UTC_TIMESTAMP() WHERE NOT EXISTS (SELECT 1 FROM Parsable_job WHERE url='https://api.hh.ru')")

def downgrade():
    op.drop_column("vacancies", "source_url")
    op.drop_column("vacancies", "hh_id")
    op.drop_table("sessions")
