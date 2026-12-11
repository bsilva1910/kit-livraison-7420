"""A requirement sent back to be reviewed by the PO (À revoir)

Revision ID: 0009
Revises: 0008
Create Date: 2026-10-21

Workshop of 21/10/2026: of the requirements delivered in dev, the PO validates some, and sends others back (« retour à
l'envoyeur, ta spec est à revoir »), with a reason. Such a requirement no longer waits for validation: it waits for its
text to be rewritten; a rewrite, or a validation, clears the mark.
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hub_requirement_changes") as batch:
        batch.add_column(sa.Column("review_reason", sa.Text(), nullable=True))
        batch.add_column(sa.Column("review_by", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("review_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("hub_requirement_changes") as batch:
        for column in ("review_at", "review_by", "review_reason"):
            batch.drop_column(column)
