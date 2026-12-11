"""The rights of the hub on the shared contract, and the requests to check that a tech admin ignored

Revision ID: 0045
Revises: 0044
Create Date: 2026-12-08

Droits partagés (07/12/2026, task 10): the hub serves the contract for itself (/health/droits/*). A role taken away keeps
its row of hub_people (ended_at), who gave it and when (granted_by, granted_at); every change goes to hub_role_history.
A request to check (an access refused, a request of the portal) ignored with a word: hub_rights_requests_ignored. Only
additions: nullable columns and two new tables.
"""

import sqlalchemy as sa
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hub_people", sa.Column("ended_at", sa.DateTime(), nullable=True))
    op.add_column("hub_people", sa.Column("granted_by", sa.String(length=200), nullable=True))
    op.add_column("hub_people", sa.Column("granted_at", sa.DateTime(), nullable=True))
    op.create_table(
        "hub_role_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uid", sa.String(length=128), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("perimeter", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("replaced", sa.Text(), nullable=True),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("by_as", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hub_role_history_uid", "hub_role_history", ["uid"])
    op.create_table(
        "hub_rights_requests_ignored",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uid", sa.String(length=200), nullable=False),
        sa.Column("project", sa.String(length=100), nullable=False),
        sa.Column("word", sa.String(length=300), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hub_rights_requests_ignored_project", "hub_rights_requests_ignored", ["project"])


def downgrade() -> None:
    op.drop_index("ix_hub_rights_requests_ignored_project", table_name="hub_rights_requests_ignored")
    op.drop_table("hub_rights_requests_ignored")
    op.drop_index("ix_hub_role_history_uid", table_name="hub_role_history")
    op.drop_table("hub_role_history")
    op.drop_column("hub_people", "granted_at")
    op.drop_column("hub_people", "granted_by")
    op.drop_column("hub_people", "ended_at")
