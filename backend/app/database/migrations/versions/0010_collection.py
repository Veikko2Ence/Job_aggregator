"""Source queue, raw import records and publication ownership."""
from alembic import op
from sqlalchemy import Column, ForeignKey
from sqlalchemy.dialects.mysql import BIGINT
from app.database.models import collection_jobs, vacancy_publications, raw_vacancies

revision = "0010"
down_revision = "0009"


def upgrade():
    for table in (collection_jobs, vacancy_publications, raw_vacancies):
        table.create(op.get_bind())
    op.add_column("collection_runs", Column("job_id", BIGINT(unsigned=True),
        ForeignKey("collection_jobs.id", name="fk_collection_job", ondelete="RESTRICT")))
    op.execute("""INSERT INTO vacancy_publications
        (vacancy_id, source_id, external_id, original_url, manual)
        SELECT id, parsable_job_id, fingerprint, source_url, parsable_job_id IS NULL
        FROM vacancies WHERE source_url IS NOT NULL""")


def downgrade():
    op.drop_constraint("fk_collection_job", "collection_runs", type_="foreignkey")
    op.drop_column("collection_runs", "job_id")
    for table in (raw_vacancies, vacancy_publications, collection_jobs):
        table.drop(op.get_bind())
