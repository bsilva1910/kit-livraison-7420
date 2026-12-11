"""The first and last names of a person, as the SSO gives them

Revision ID: 0016
Revises: 0015
Create Date: 2026-10-28

Bruno, 28/10/2026: a-livrer.json, read by the Jenkins job of the integrator, names the PO of the project with their UID,
e-mail, first name and last name (Baptiste Cuchet asks for the e-mail to tell the PO the update is in service). The
Access rights screen types one name; the SSO gives the two apart at each sign-in: kept here, so that the file says
them exactly. Empty: the name typed is split at its first space.
"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hub_people", sa.Column("given_name", sa.String(length=100), nullable=True))
    op.add_column("hub_people", sa.Column("family_name", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("hub_people", "family_name")
    op.drop_column("hub_people", "given_name")
