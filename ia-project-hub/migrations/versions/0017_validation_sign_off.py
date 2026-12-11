"""The justification and the proof of the validation of a requirement

Revision ID: 0017
Revises: 0016
Create Date: 2026-10-30

Bruno, 30/10/2026: the PO validates a requirement in a window that says who signs it off and when, why (the
justification), and may add a screenshot of the delivery as proof. Kept on the change of the requirement; the file
itself lives under DATA_DIR/justificatifs/<project>/.
"""

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hub_requirement_changes", sa.Column("validation_note", sa.Text(), nullable=True))
    op.add_column("hub_requirement_changes", sa.Column("validation_capture", sa.String(length=300), nullable=True))


def downgrade() -> None:
    op.drop_column("hub_requirement_changes", "validation_capture")
    op.drop_column("hub_requirement_changes", "validation_note")
