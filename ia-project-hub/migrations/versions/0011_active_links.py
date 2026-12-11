"""Each link of a project is active or not (Active box of the pencil)

Revision ID: 0011
Revises: 0010
Create Date: 2026-10-22

Bruno, 22/10/2026: the « Access to... » button only shows the environments set as active, and the badge of the project
says the highest of them (« TPRM a une adresse de production, mais il n'est pas en production »). Every address set
before stays active: nothing changes until the tech admin unticks it.
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hub_addresses") as batch:
        batch.add_column(sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    op.execute("DELETE FROM hub_addresses WHERE url = ''")  # an environment switched off without an address of its own
    with op.batch_alter_table("hub_addresses") as batch:
        batch.drop_column("active")
