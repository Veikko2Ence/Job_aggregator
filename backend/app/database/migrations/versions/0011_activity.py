"""Timestamp searches and vacancies, track notifications and cleanup."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import BIGINT

revision = "0011"
down_revision = "0010"


def upgrade():
    for table in ("vacancies", "search_history"):
        op.add_column(table, sa.Column("created_at", sa.DateTime(), nullable=False,
                                      server_default=sa.text("CURRENT_TIMESTAMP")))
    op.create_table(
        "notifications",
        sa.Column("id", BIGINT(unsigned=True), primary_key=True),
        sa.Column("user_id", BIGINT(unsigned=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vacancy_id", BIGINT(unsigned=True), sa.ForeignKey("vacancies.id", ondelete="SET NULL")),
        sa.Column("message", sa.String(512), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("delivered_at", sa.DateTime),
        sa.Column("read_at", sa.DateTime),
        sa.UniqueConstraint("user_id", "vacancy_id", name="uq_notification_recipient"),
    )
    op.create_index("ix_notification_delivery", "notifications", ["user_id", "delivered_at"])
    op.create_table(
        "cleanup_state",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("last_run", sa.DateTime),
        sa.Column("removed", sa.Integer, nullable=False, server_default="0"),
    )
    op.execute("INSERT INTO cleanup_state(id) VALUES (1)")


def downgrade():
    op.drop_table("cleanup_state")
    op.drop_table("notifications")
    for table in ("search_history", "vacancies"):
        op.drop_column(table, "created_at")
