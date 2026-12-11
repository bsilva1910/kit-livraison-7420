"""The Christmas character (9th door of the advent calendar)

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-03

The character the quiz gave each person, and the head they wear in their badge. One new table, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_advent_characters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("character", sa.String(length=30), nullable=False),
        sa.Column("head", sa.String(length=30), nullable=False, server_default=""),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("answered_at", sa.DateTime(), nullable=False),
        sa.Column("adopted_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("login", "trial", name="uq_hub_advent_characters_person"),
    )


def downgrade() -> None:
    op.drop_table("hub_advent_characters")
