"""The last sign-in of each person declared, through the SSO, and what it gave

Revision ID: 0014
Revises: 0013
Create Date: 2026-10-26

Bruno, 26/10/2026: Damien, PO on the Access rights screen, was a reader once signed in, and nothing said so (« ce genre
d'erreur ne peut pas arriver »). The person is found by the UID the SSO gives only; each sign-in is written on their
row (when, and the UID, user name and e-mail the SSO gave), and the screen says who never signed in. The people
declared before have never signed in, for the hub.
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hub_people") as batch:
        batch.add_column(sa.Column("seen_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("seen_as", sa.String(length=200), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("hub_people") as batch:
        batch.drop_column("seen_as")
        batch.drop_column("seen_at")
