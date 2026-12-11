"""The e-mail address of a person (Teams link of a PO), and the releases with their audit

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-21

Workshop of 21/10/2026: the PO and co-POs of a project on its Summary tab, with a Teams link; a Release page on the
production hub (a zip dropped, asked for dev then for prod, fetched by the Jenkins job of the integrator), every request
kept for the audit.
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hub_people") as batch:
        batch.add_column(sa.Column("email", sa.String(length=200), nullable=True))
    op.create_table(
        "hub_releases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.String(length=40), nullable=False),
        sa.Column("depot", sa.String(length=60), nullable=False),
        sa.Column("version", sa.String(length=40), nullable=False),
        sa.Column("filename", sa.String(length=200), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("uploaded_by", sa.String(length=200), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(), nullable=False),
        sa.Column("dev_asked_at", sa.DateTime(), nullable=True),
        sa.Column("dev_fetched_at", sa.DateTime(), nullable=True),
        sa.Column("prod_asked_at", sa.DateTime(), nullable=True),
        sa.Column("prod_fetched_at", sa.DateTime(), nullable=True),
        sa.Column("purged_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "hub_release_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("release_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["release_id"], ["hub_releases.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("hub_release_events")
    op.drop_table("hub_releases")
    with op.batch_alter_table("hub_people") as batch:
        batch.drop_column("email")
