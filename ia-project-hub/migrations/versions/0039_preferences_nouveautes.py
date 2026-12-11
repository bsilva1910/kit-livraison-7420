"""The preferences of a person (16th door) and the version whose news they have read (17th door)

Revision ID: 0039
Revises: 0038
Create Date: 2026-12-03

Two new tables, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_preferences",
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("theme", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("language", sa.String(length=5), nullable=False, server_default=""),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("login"),
    )
    op.create_table(
        "hub_news_seen",
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("app", sa.String(length=60), nullable=False),
        sa.Column("version", sa.String(length=40), nullable=False),
        sa.Column("delivery", sa.Integer(), nullable=False),
        sa.Column("seen_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("login", "app"),
    )


def downgrade() -> None:
    op.drop_table("hub_news_seen")
    op.drop_table("hub_preferences")
