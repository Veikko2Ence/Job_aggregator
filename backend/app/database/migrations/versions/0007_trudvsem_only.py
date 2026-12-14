"""Disable retired sources without losing vacancies or favorites."""
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    op.execute("""UPDATE Parsable_job SET active=0
        WHERE url IN ('https://api.hh.ru', 'https://api.theirstack.com')""")


def downgrade():
    op.execute("""UPDATE Parsable_job SET active=1
        WHERE url IN ('https://api.hh.ru', 'https://api.theirstack.com')""")
