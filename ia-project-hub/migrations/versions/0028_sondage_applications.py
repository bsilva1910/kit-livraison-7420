"""The application where a survey of the month was answered, and what a person chose instead of answering

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-03

Bruno, 03/12/2026: « ajoute aussi le sondage dans les autres applications ». One new column; then « il faut pouvoir
fermer cet écran et qu'il ne revienne pas, et répondre plus tard » : one new table. Nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hub_survey_answers", sa.Column("source", sa.String(length=60), nullable=False, server_default=""))
    op.create_table(
        "hub_survey_choices",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("month", sa.String(length=7), nullable=False),
        sa.Column("login", sa.String(length=200), nullable=False),
        sa.Column("choice", sa.String(length=10), nullable=False),
        sa.Column("chosen_on", sa.Date(), nullable=False),
        sa.UniqueConstraint("month", "login", name="uq_hub_survey_choice"),
    )


def downgrade() -> None:
    op.drop_table("hub_survey_choices")
    op.drop_column("hub_survey_answers", "source")
