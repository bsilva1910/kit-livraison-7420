"""The settings of the portal for everybody on the server, set by the tech admin: the season of the Seasonal theme

Revision ID: 0018
Revises: 0017
Create Date: 2026-10-30

Bruno, 30/10/2026: « on pourrait assigner le thème dans les settings d'IA Hub pour définir le thème associé à seasonal
pour tout le monde ». One row per setting; nothing stored = its default (the season: auto, the calendar of the kit).
"""

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_settings",
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("changed_by", sa.String(length=200), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("hub_settings")
