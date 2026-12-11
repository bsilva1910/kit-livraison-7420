"""The election of the doors (11th door of the advent calendar) and the true or false on AI (23rd)

Revision ID: 0034
Revises: 0033
Create Date: 2026-12-03

Three hearts per person, each on a door (0: taken back); the answer of a person to each statement. Two new tables,
nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_advent_hearts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("slot", sa.Integer(), nullable=False),
        sa.Column("door", sa.Integer(), nullable=False),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("login", "slot", "trial", name="uq_hub_advent_heart"),
    )
    op.create_table(
        "hub_advent_answers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("statement", sa.String(length=40), nullable=False),
        sa.Column("said", sa.Boolean(), nullable=True),
        sa.Column("trial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("answered_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("login", "statement", "trial", name="uq_hub_advent_answer"),
    )


def downgrade() -> None:
    op.drop_table("hub_advent_answers")
    op.drop_table("hub_advent_hearts")
