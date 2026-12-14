"""Register the public vacancy source."""
from alembic import op

revision = "0003"
down_revision = "0002"

def upgrade():
    op.execute("""INSERT INTO Parsable_job (name,url,active,created)
        SELECT 'Работа России','https://opendata.trudvsem.ru',1,UTC_TIMESTAMP()
        WHERE NOT EXISTS (SELECT 1 FROM Parsable_job WHERE url='https://opendata.trudvsem.ru')""")

def downgrade():
    op.execute("""DELETE FROM Parsable_job WHERE url='https://opendata.trudvsem.ru'
        AND NOT EXISTS (SELECT 1 FROM vacancies WHERE parsable_job_id=Parsable_job.id)""")
