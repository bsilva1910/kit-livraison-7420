"""The existing requirements a new one is linked to (Liée à)

Revision ID: 0010
Revises: 0009
Create Date: 2026-10-22

Workshop of 21/10/2026 (00:36:10, 00:36:57): when the language model finds existing requirements that the new one adds
to or updates, the PO confirms which ones are related, and the new one is posted with them, « pour contextualiser ».
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hub_requirement_changes") as batch:
        batch.add_column(sa.Column("links", sa.String(length=300), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("hub_requirement_changes") as batch:
        batch.drop_column("links")
