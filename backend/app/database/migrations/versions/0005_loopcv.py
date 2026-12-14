"""Register the LoopCV vacancy source."""
from alembic import op

revision = "0005"
down_revision = "0004"

def upgrade():
    op.execute("""INSERT INTO Parsable_job (name,url,active,created)
        SELECT 'LoopCV','https://b2b-api.loopcv.com',1,UTC_TIMESTAMP()
        WHERE NOT EXISTS (SELECT 1 FROM Parsable_job WHERE url='https://b2b-api.loopcv.com')""")

def downgrade():
    op.execute("""DELETE FROM Parsable_job WHERE url='https://b2b-api.loopcv.com'
        AND NOT EXISTS (SELECT 1 FROM vacancies WHERE parsable_job_id=Parsable_job.id)""")
