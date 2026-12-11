"""Requirements carried from one hub to another (Tech admin > Synchronisation)

Revision ID: 0012
Revises: 0011
Create Date: 2026-10-26

Bruno, 26/10/2026: requirements typed for GovCo on the hub of the development server have to reach the production hub.
A change brought by a signed export remembers where it comes from (origin) and what it said when it came (synced_hash):
a second import updates it rather than adding it twice, and tells a local change made since from an untouched one.
Every export and import is kept for the audit.
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hub_requirement_changes") as batch:
        batch.add_column(sa.Column("origin", sa.String(length=300), nullable=True))
        batch.add_column(sa.Column("synced_hash", sa.String(length=64), nullable=True))
    op.create_table(
        "hub_requirement_syncs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("direction", sa.String(length=10), nullable=False),
        sa.Column("source", sa.String(length=300), nullable=False),
        sa.Column("exported_at", sa.DateTime(), nullable=False),
        sa.Column("exported_by", sa.String(length=200), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("projects", sa.String(length=300), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("hub_requirement_syncs")
    with op.batch_alter_table("hub_requirement_changes") as batch:
        batch.drop_column("synced_hash")
        batch.drop_column("origin")
