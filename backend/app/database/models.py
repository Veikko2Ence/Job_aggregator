"""SQLAlchemy Core metadata for the JobAgg MySQL schema."""

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

metadata = sa.MetaData(
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    },
)


def table(name: str, *columns: sa.Column) -> sa.Table:
    return sa.Table(
        name, metadata, *columns, mysql_engine="InnoDB", mysql_charset="utf8mb4"
    )


def id_column() -> sa.Column:
    return sa.Column(
        "id", mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )


def reference(
    name: str,
    target: str,
    on_delete: str,
    *,
    nullable: bool = False,
    primary_key: bool = False,
) -> sa.Column:
    return sa.Column(
        name,
        mysql.BIGINT(unsigned=True),
        sa.ForeignKey(target, ondelete=on_delete),
        nullable=nullable,
        primary_key=primary_key,
        autoincrement=False,
    )


roles = table(
    "roles",
    id_column(),
    sa.Column("name", sa.String(32), nullable=False, unique=True),
)

users = table(
    "users",
    id_column(),
    sa.Column("email", sa.String(254), nullable=False, unique=True),
    sa.Column("password_hash", sa.String(255), nullable=False),
    reference("roles_id", "roles.id", "RESTRICT"),
)

location = table(
    "location",
    id_column(),
    sa.Column("country", sa.String(120), nullable=False),
    sa.Column("city", sa.String(120)),
    sa.Column("region", sa.String(120)),
)

profiles = table(
    "profiles",
    reference("user_id", "users.id", "CASCADE", primary_key=True),
    sa.Column("name", sa.String(120)),
    reference("location_id", "location.id", "SET NULL", nullable=True),
    sa.Column("format_work", sa.String(32)),
    sa.Column("desired_position", sa.String(255)),
    sa.Column("keywords", sa.String(500)),
    sa.Column("notification", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("created_profile", sa.DateTime, nullable=False),
    sa.Column("description", sa.Text),
)

skills = table(
    "skills",
    id_column(),
    sa.Column("name", sa.String(120), nullable=False, unique=True),
    sa.Column("slug", sa.String(150), nullable=False, unique=True),
)

profile_skills = table(
    "profile_skills",
    reference("profile_id", "profiles.user_id", "CASCADE", primary_key=True),
    reference("skills_id", "skills.id", "RESTRICT", primary_key=True),
)

company = table(
    "company",
    id_column(),
    sa.Column("name", sa.String(255), nullable=False),
)

parsable_job = table(
    "Parsable_job",
    id_column(),
    sa.Column("name", sa.String(150), nullable=False),
    sa.Column("url", sa.String(1000), nullable=False),
    sa.Column("status", sa.String(24)),
    sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.Column("config", sa.JSON()),
    sa.Column("last_parsed", sa.DateTime),
    sa.Column("created", sa.DateTime, nullable=False),
)

vacancies = table(
    "vacancies",
    id_column(),
    sa.Column("title", sa.String(255), nullable=False),
    reference("location_id", "location.id", "SET NULL", nullable=True),
    reference("company_id", "company.id", "SET NULL", nullable=True),
    reference("parsable_job_id", "Parsable_job.id", "RESTRICT", nullable=True),
    sa.Column("salary_min", sa.Numeric(12, 2)),
    sa.Column("salary_max", sa.Numeric(12, 2)),
    sa.Column("salary_currency", sa.CHAR(3)),
    sa.Column("work_format", sa.String(32)),
    sa.Column("employment_type", sa.String(32)),
    sa.Column("experience", sa.String(32)),
    sa.Column("description", sa.Text),
    sa.Column("requirements", sa.Text),
    sa.Column("contacts", sa.JSON(none_as_null=True)),
    sa.Column("fingerprint", sa.CHAR(64), index=True),
    sa.Column("status", sa.String(24), nullable=False),
)

vacancy_skills = table(
    "vacancy_skills",
    reference("vacancy_id", "vacancies.id", "CASCADE", primary_key=True),
    reference("skills_id", "skills.id", "RESTRICT", primary_key=True),
)

favorites = table(
    "favorites",
    reference("user_id", "users.id", "CASCADE", primary_key=True),
    reference("vacancy_id", "vacancies.id", "CASCADE", primary_key=True),
)

search_history = table(
    "search_history",
    id_column(),
    reference("user_id", "users.id", "CASCADE"),
    sa.Column("query_text", sa.String(500)),
    sa.Column("filters", sa.JSON(none_as_null=True), nullable=False),
    sa.Column("sort_by", sa.String(24), nullable=False),
)

moderation_log = table(
    "moderation_log",
    id_column(),
    reference("user_id", "users.id", "SET NULL", nullable=True),
    sa.Column("object_id", mysql.BIGINT(unsigned=True), nullable=False),
    sa.Column("object_type", sa.String(32), nullable=False),
    sa.Column("action", sa.String(32), nullable=False),
)

sessions = table(
    "sessions",
    sa.Column("digest", sa.CHAR(64), primary_key=True),
    reference("user_id", "users.id", "CASCADE"),
    sa.Column("expires_at", sa.DateTime, nullable=False, index=True),
)
vacancies.append_column(sa.Column("hh_id", sa.String(64), unique=True))
vacancies.append_column(sa.Column("source_url", sa.String(1000)))
vacancies.append_column(sa.Column("published_at", sa.Date()))
vacancies.append_column(sa.Column("schedule", sa.String(120)))

collection_runs = table(
    "collection_runs",
    id_column(),
    reference("source_id", "Parsable_job.id", "RESTRICT"),
    sa.Column("started_at", sa.DateTime, nullable=False),
    sa.Column("status", sa.String(24), nullable=False),
    sa.Column("created", sa.Integer, nullable=False),
    sa.Column("updated", sa.Integer, nullable=False),
    sa.Column("skipped", sa.Integer, nullable=False),
    sa.Column("message", sa.String(500), nullable=False),
)

vacancy_publications = table(
    "vacancy_publications", id_column(),
    reference("vacancy_id", "vacancies.id", "CASCADE"),
    reference("source_id", "Parsable_job.id", "RESTRICT", nullable=True),
    sa.Column("external_id", sa.String(255)),
    sa.Column("original_url", sa.String(1000), nullable=False),
    sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.Column("inactive_since", sa.DateTime),
    sa.Column("manual", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("employer_ref", sa.String(255)),
    sa.UniqueConstraint("source_id", "external_id", name="uq_publication_external"),
)

collection_jobs = table(
    "collection_jobs", id_column(),
    sa.Column("source_ids", sa.JSON, nullable=False),
    sa.Column("pending_key", sa.CHAR(64), unique=True),
    sa.Column("scheduled", sa.Boolean, nullable=False),
    sa.Column("status", sa.String(24), nullable=False),
    sa.Column("queued_at", sa.DateTime, nullable=False),
    sa.Column("finished_at", sa.DateTime),
)
collection_runs.append_column(reference("job_id", "collection_jobs.id", "RESTRICT", nullable=True))

raw_vacancies = table(
    "raw_vacancies", id_column(),
    reference("run_id", "collection_runs.id", "CASCADE"),
    reference("publication_id", "vacancy_publications.id", "SET NULL", nullable=True),
    sa.Column("payload", sa.JSON),
    sa.Column("error", sa.String(255)),
)

for dated in (vacancies, search_history):
    dated.append_column(sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()))

notifications = table(
    "notifications",
    id_column(),
    reference("user_id", "users.id", "CASCADE"),
    reference("vacancy_id", "vacancies.id", "SET NULL", nullable=True),
    sa.Column("message", sa.String(512), nullable=False),
    sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    sa.Column("delivered_at", sa.DateTime),
    sa.Column("read_at", sa.DateTime),
    sa.UniqueConstraint("user_id", "vacancy_id", name="uq_notification_recipient"),
    sa.Index("ix_notification_delivery", "user_id", "delivered_at"),
)

cleanup_state = table(
    "cleanup_state",
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
    sa.Column("last_run", sa.DateTime),
    sa.Column("removed", sa.Integer, nullable=False, server_default="0"),
)
