"""The readings of the server of the hub: processor, memory, disk and database, every five minutes

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-01

Bruno, 01/12/2026: « récupérer des indicateurs de la charge machine [...] le CPU, la RAM, l'espace disque [...] et la
taille de la base ». One new table, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_machine_samples",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("taken_at", sa.DateTime(), nullable=False),
        sa.Column("cpu", sa.Float(), nullable=True),
        sa.Column("load", sa.Float(), nullable=True),
        sa.Column("cores", sa.Integer(), nullable=True),
        sa.Column("memory_used", sa.BigInteger(), nullable=True),
        sa.Column("memory_total", sa.BigInteger(), nullable=True),
        sa.Column("disk_used", sa.BigInteger(), nullable=True),
        sa.Column("disk_total", sa.BigInteger(), nullable=True),
        sa.Column("uptime", sa.Float(), nullable=True),
        sa.Column("base_bytes", sa.BigInteger(), nullable=True),
        sa.Column("base_connections", sa.Integer(), nullable=True),
        sa.Column("base_cache", sa.Float(), nullable=True),
        sa.Column("schemas", sa.Text(), nullable=False, server_default="{}"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hub_machine_samples_taken_at", "hub_machine_samples", ["taken_at"])


def downgrade() -> None:
    op.drop_index("ix_hub_machine_samples_taken_at", table_name="hub_machine_samples")
    op.drop_table("hub_machine_samples")
