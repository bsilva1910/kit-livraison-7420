"""The Planning of the tech admin: the follow-up of each project, its journal and the deliveries handed to the bank

Revision ID: 0013
Revises: 0012
Create Date: 2026-10-26

Bruno, 26/10/2026: « une vue planning des projets avec les dates, l'état, les dernières livraisons sur GitHub pour
transfert côté BNP et éventuellement des statuts que je pourrais mettre à jour ». What the survey knows is in the pages
(site/planning.json); what the tech admin sets by hand is here. Nothing is ever deleted from the journal or the
transfers.
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_project_follow",
        sa.Column("project", sa.String(length=40), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("next_step", sa.Text(), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("next_workshop", sa.Date(), nullable=True),
        sa.Column("changed_by", sa.String(length=200), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("project"),
    )
    op.create_table(
        "hub_project_notes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "hub_bank_transfers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.String(length=40), nullable=False),
        sa.Column("depot", sa.String(length=60), nullable=False),
        sa.Column("delivery", sa.Integer(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("hub_bank_transfers")
    op.drop_table("hub_project_notes")
    op.drop_table("hub_project_follow")
