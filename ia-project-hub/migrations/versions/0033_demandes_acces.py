"""The access requests from the CTO Office Portal (door 19 of the advent calendar)

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-03

One new table, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_access_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.String(length=60), nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("asked_at", sa.DateTime(), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False, server_default="attente"),
        sa.Column("word", sa.Text(), nullable=False, server_default=""),
        sa.Column("decided_by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("opened_by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("opened_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hub_access_requests_project", "hub_access_requests", ["project"])
    op.create_index("ix_hub_access_requests_login", "hub_access_requests", ["login"])


def downgrade() -> None:
    op.drop_table("hub_access_requests")
