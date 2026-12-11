"""The idea box of the CTO Office Portal (7th door of the advent calendar)

Revision ID: 0030
Revises: 0028
Create Date: 2026-12-03

One row per idea (its sentence, a word of explanation, the application or a new one, the answer of the PO), one per
person who supports it. Two new tables, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0030"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_ideas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("sentence", sa.String(length=200), nullable=False),
        sa.Column("why", sa.String(length=800), nullable=False, server_default=""),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("dropped_at", sa.DateTime(), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=True),
        sa.Column("state", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("answer", sa.String(length=600), nullable=False, server_default=""),
        sa.Column("answered_by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("answered_at", sa.DateTime(), nullable=True),
        sa.Column("removed_by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("removed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "hub_idea_supports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("idea_id", sa.Integer(), nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("given_at", sa.DateTime(), nullable=False),
        sa.Column("removed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["idea_id"], ["hub_ideas.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idea_id", "login", name="uq_hub_idea_supports_person"),
    )


def downgrade() -> None:
    op.drop_table("hub_idea_supports")
    op.drop_table("hub_ideas")
