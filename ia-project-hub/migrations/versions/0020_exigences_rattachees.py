"""An EXPO gone back to the requirement of the list it was made from

Revision ID: 0020
Revises: 0019
Create Date: 2026-11-12

Bruno, 12/11/2026: the requirements made EXPO by « Autre exigence » go back to their EX, by themselves, on every hub
(modifications.rejoin). The EXPO row stays as a mark, with the number it went back to: the export carries it, so the
other hub does the same, and an older file never brings the EXPO back.
"""

import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hub_requirement_changes", sa.Column("rejoined_to", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("hub_requirement_changes", "rejoined_to")
