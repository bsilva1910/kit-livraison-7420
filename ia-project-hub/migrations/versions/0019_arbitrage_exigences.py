"""Who said a requirement typed here is the same as the one of the list under its number

Revision ID: 0019
Revises: 0018
Create Date: 2026-11-03

Bruno, 03/11/2026: two series of numbers, EX-nnn (the repository) and EXPO-nnn (typed on a hub). A requirement typed here
under a number the list holds, with another text, is most often the same one reworded when it was carried over: a person
says so on the Synchronisation screen, and it no longer waits there. Kept on the change of the requirement.
"""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hub_requirement_changes", sa.Column("arbitrated_by", sa.String(length=200), nullable=True))
    op.add_column("hub_requirement_changes", sa.Column("arbitrated_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("hub_requirement_changes", "arbitrated_at")
    op.drop_column("hub_requirement_changes", "arbitrated_by")
