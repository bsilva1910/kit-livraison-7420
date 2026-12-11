"""The requests for help sent from the applications (14th door of the advent calendar)

Revision ID: 0038
Revises: 0037
Create Date: 2026-12-03

One new table, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_help_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("app", sa.String(length=60), nullable=False),
        sa.Column("project", sa.String(length=60), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("word", sa.Text(), nullable=False),
        sa.Column("screen", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("path", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("version", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("env", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sent_at", sa.DateTime(), nullable=False),
        sa.Column("done_at", sa.DateTime(), nullable=True),
        sa.Column("done_by", sa.String(length=200), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hub_help_requests_project", "hub_help_requests", ["project", "sent_at"])


def downgrade() -> None:
    op.drop_index("ix_hub_help_requests_project", table_name="hub_help_requests")
    op.drop_table("hub_help_requests")
