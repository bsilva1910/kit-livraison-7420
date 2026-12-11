"""Requirements changed on the portal: added, edited, cancelled

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_requirement_changes",
        sa.Column("project", sa.String(length=40), nullable=False),
        sa.Column("number", sa.String(length=10), nullable=False),
        sa.Column("added", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("persona", sa.String(length=200), nullable=True),
        sa.Column("function", sa.String(length=200), nullable=True),
        sa.Column("role", sa.String(length=200), nullable=True),
        sa.Column("want", sa.Text(), nullable=True),
        sa.Column("so_that", sa.Text(), nullable=True),
        sa.Column("screen", sa.String(length=300), nullable=True),
        sa.Column("cancelled_reason", sa.Text(), nullable=True),
        sa.Column("changed_by", sa.String(length=200), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("project", "number"),
    )


def downgrade() -> None:
    op.drop_table("hub_requirement_changes")
