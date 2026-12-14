"""Replace LoopCV while retaining any referenced historical records."""
from alembic import op
from sqlalchemy import text

LOOP = "https://b2b-api.loopcv.com"
STACK = "https://api.theirstack.com"
revision = "0006"
down_revision = "0005"


def replace_source(old, new, name):
    conn = op.get_bind()
    conn.execute(text("UPDATE Parsable_job SET active=0 WHERE url=:old"), {"old": old})
    conn.execute(text("""DELETE FROM Parsable_job WHERE url=:old
        AND NOT EXISTS (SELECT 1 FROM vacancies WHERE parsable_job_id=Parsable_job.id)"""), {"old": old})
    conn.execute(text("""INSERT INTO Parsable_job (name,url,active,created)
        SELECT :name,:url,1,UTC_TIMESTAMP()
        WHERE NOT EXISTS (SELECT 1 FROM Parsable_job WHERE url=:url)"""), {"name": name, "url": new})
    conn.execute(text("UPDATE Parsable_job SET active=1 WHERE url=:url"), {"url": new})


def upgrade():
    replace_source(LOOP, STACK, "TheirStack")


def downgrade():
    replace_source(STACK, LOOP, "LoopCV")
