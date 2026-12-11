"""The card of a model of the gateway: its size, its knowledge cut-off and its modalities

Revision ID: 0043
Revises: 0042
Create Date: 2026-12-07

Baptiste Cuchet, 07/12/2026: the size when the name does not say it (mistral-medium-3.5-ITG, d3-ITG, bge-m3), the date of
cut-off, the modalities (vision, OCR...). Three columns that accept nothing, nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hub_llm_models", sa.Column("size", sa.Float(), nullable=True))
    op.add_column("hub_llm_models", sa.Column("cutoff", sa.String(length=7), nullable=False, server_default=""))
    op.add_column("hub_llm_models", sa.Column("modalities", sa.Text(), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("hub_llm_models", "modalities")
    op.drop_column("hub_llm_models", "cutoff")
    op.drop_column("hub_llm_models", "size")
