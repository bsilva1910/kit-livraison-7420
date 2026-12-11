"""Addresses of the deliverables, set in the Settings tab of a project and shared by everybody on the server

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-16
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_addresses",
        sa.Column("depot", sa.String(length=60), nullable=False),
        sa.Column("env", sa.String(length=10), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("changed_by", sa.String(length=200), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("depot", "env"),
    )


def downgrade() -> None:
    op.drop_table("hub_addresses")
