"""The scores of the delivery round, the game of the 12-13 door of the advent calendar

Revision ID: 0035
Revises: 0034
Create Date: 2026-12-03

The best game of each person, for the ranking. One new table, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_tour_scores",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("deliveries", sa.Integer(), nullable=False),
        sa.Column("calm", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("games", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("reached_at", sa.DateTime(), nullable=False),
        sa.Column("played_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("login", "trial", name="uq_hub_tour_person"),
    )


def downgrade() -> None:
    op.drop_table("hub_tour_scores")
