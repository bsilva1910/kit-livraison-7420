"""The gateway of the language model: the models it offers, its readings every five minutes, its arrivals and withdrawals

Revision ID: 0040
Revises: 0039
Create Date: 2026-12-07

Bruno, 07/12/2026: the hub watches the gateway of the bank (passerelle.py). Three new tables, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hub_llm_models",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("first_seen", sa.DateTime(), nullable=False),
        sa.Column("last_seen", sa.DateTime(), nullable=False),
        sa.Column("gone_at", sa.DateTime(), nullable=True),
        sa.Column("kind", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("uses", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("context", sa.Integer(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("changed_by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("changed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("name"),
    )
    op.create_table(
        "hub_llm_samples",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("taken_at", sa.DateTime(), nullable=False),
        sa.Column("model", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("ok", sa.Boolean(), nullable=False),
        sa.Column("ms", sa.Integer(), nullable=True),
        sa.Column("reason", sa.String(length=20), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hub_llm_samples_taken_at", "hub_llm_samples", ["taken_at"])
    op.create_index("ix_hub_llm_samples_model_id", "hub_llm_samples", ["model", "id"])  # the last sample of each model
    op.create_table(
        "hub_llm_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("model", sa.String(length=200), nullable=False),
        sa.Column("what", sa.String(length=10), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("hub_llm_events")
    op.drop_index("ix_hub_llm_samples_model_id", table_name="hub_llm_samples")
    op.drop_index("ix_hub_llm_samples_taken_at", table_name="hub_llm_samples")
    op.drop_table("hub_llm_samples")
    op.drop_table("hub_llm_models")
