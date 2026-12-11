"""The comings without rights read in the journals of the applications, for the dashboard of the tech admin

Revision ID: 0041
Revises: 0040
Create Date: 2026-12-07

Bruno, 07/12/2026: « personnes non autorisées essayant d'accéder (on a l'info dans les logs déjà) ». One new table.
"""

import sqlalchemy as sa
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_access_refusals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.String(length=100), nullable=False),
        sa.Column("env", sa.String(length=10), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("uid", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("login", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("name", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("why", sa.String(length=300), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project", "env", "at", "uid", "rank", name="uq_hub_access_refusal"),
    )
    op.create_index("ix_hub_access_refusals_at", "hub_access_refusals", ["at"])


def downgrade() -> None:
    op.drop_index("ix_hub_access_refusals_at", table_name="hub_access_refusals")
    op.drop_table("hub_access_refusals")
