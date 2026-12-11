"""Four links per project: Proto, Dev, UAT and Prod, instead of Proto, Dev and Int (Prod)

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-21

Bruno, 21/10/2026: « Pour la prod c'est l'actuel lien int ». Nothing is lost: the Int (Prod) address of a deliverable
becomes its Prod address. UAT is new, empty until it is set.
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE hub_addresses SET env = 'prod' WHERE env = 'int'")


def downgrade() -> None:
    op.execute("DELETE FROM hub_addresses WHERE env = 'uat'")
    op.execute("UPDATE hub_addresses SET env = 'int' WHERE env = 'prod'")
