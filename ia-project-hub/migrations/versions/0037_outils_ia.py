"""AI at the bank: the AI tools, the golden rules and what our applications do with AI

Revision ID: 0037
Revises: 0035
Create Date: 2026-12-03

Two new tables, left empty (the tech admin types what is in them), nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0037"
down_revision = "0035"
branch_labels = None
depends_on = None

TEXTS = ("purpose", "audience", "example", "access", "allowed", "forbidden")


def upgrade() -> None:
    op.create_table(
        "hub_ai_tools",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("needs", sa.String(length=200), nullable=False, server_default=""),
        *[sa.Column(name + suffix, sa.Text(), nullable=False, server_default="") for name in TEXTS for suffix in ("", "_en")],
        sa.Column("link", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("changed_by", sa.String(length=200), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.Column("removed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "hub_ai_notes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("project", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_en", sa.Text(), nullable=False),
        sa.Column("link", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("changed_by", sa.String(length=200), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.Column("removed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("hub_ai_notes")
    op.drop_table("hub_ai_tools")
