"""Three links per project: Proto, Dev and Int (Prod), instead of a dev and a prod address per deliverable

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-16

Nothing is lost: the prod address of a deliverable becomes its Int (Prod) address, and the dev address of a prototype
(every prototype repository is named "<project>-proto") becomes its Proto address. The dev address of an implementation
stays the Dev address.
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE hub_addresses SET env = 'int' WHERE env = 'prod'")
    op.execute("UPDATE hub_addresses SET env = 'proto' WHERE env = 'dev' AND depot LIKE '%-proto'")


def downgrade() -> None:
    op.execute("UPDATE hub_addresses SET env = 'dev' WHERE env = 'proto'")
    op.execute("UPDATE hub_addresses SET env = 'prod' WHERE env = 'int'")
