"""The sign-ins through the SSO of somebody declared under no UID it gives

Revision ID: 0015
Revises: 0014
Create Date: 2026-10-26

Bruno, 26/10/2026: Damien, PO on the Access rights screen with « son uid bon », was still a reader. What the SSO gave
him was only in the technical log; it is now kept here and shown on the Access rights screen, next to the person
declared who looks like him (same e-mail address, user name or name), until somebody is declared under that UID.
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_unknown_signins",
        sa.Column("key", sa.String(length=200), nullable=False),
        sa.Column("uid", sa.String(length=20), nullable=False),
        sa.Column("received", sa.String(length=200), nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("first_at", sa.DateTime(), nullable=False),
        sa.Column("last_at", sa.DateTime(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("hub_unknown_signins")
