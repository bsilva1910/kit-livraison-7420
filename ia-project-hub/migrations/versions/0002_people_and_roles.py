"""People and roles: administrator, reader, PO of projects

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-26
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_people",
        sa.Column("login", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("login"),
    )
    op.create_table(
        "hub_po_projects",
        sa.Column("login", sa.String(length=128), nullable=False),
        sa.Column("project", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(["login"], ["hub_people.login"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("login", "project"),
    )


def downgrade() -> None:
    op.drop_table("hub_po_projects")
    op.drop_table("hub_people")
