"""The weather of each application in production, every five minutes, for the hours of the dashboard of the tech admin

Revision ID: 0042
Revises: 0041
Create Date: 2026-12-07

Bruno, 07/12/2026: the true weather of each hour of the day. One new table.
"""

import sqlalchemy as sa
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_weather_samples",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("taken_at", sa.DateTime(), nullable=False),
        sa.Column("project", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("ms", sa.Integer(), nullable=True),
        sa.Column("errors", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hub_weather_samples_taken_at", "hub_weather_samples", ["taken_at"])


def downgrade() -> None:
    op.drop_index("ix_hub_weather_samples_taken_at", table_name="hub_weather_samples")
    op.drop_table("hub_weather_samples")
