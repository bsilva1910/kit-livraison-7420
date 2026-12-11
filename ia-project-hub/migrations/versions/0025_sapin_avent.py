"""The baubles of the tree of the IA Factory, the 5th door of the advent calendar, and the doors each person opened

Revision ID: 0025
Revises: 0024
Create Date: 2026-11-30

Bruno, 30/11/2026: « le sapin c'est canon », then « on a le nom de qui vient, ça permet de se souvenir des cases déjà
ouvertes ». Two new tables, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_advent_baubles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("first_name", sa.String(length=60), nullable=False),
        sa.Column("colour", sa.String(length=20), nullable=False),
        sa.Column("wish", sa.String(length=200), nullable=False),
        sa.Column("hung_at", sa.DateTime(), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.Column("removed_at", sa.DateTime(), nullable=True),
        sa.Column("removed_by", sa.String(length=200), nullable=False),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "hub_advent_doors",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("opened_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("hub_advent_doors")
    op.drop_table("hub_advent_baubles")
