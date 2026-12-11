"""Requirements v2: expected result, language and translation, validation by the PO, history of the versions

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-21

Bruno, 21/10/2026: the history of a requirement when it is rewritten, a requirement typed in English translated at once
into French (and the other way round), the expected result that makes it ready to be implemented, the validation by the
PO. Each change already on the portal becomes the first version of its history, signed and dated as it was.
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hub_requirement_changes") as batch:
        batch.add_column(sa.Column("expected", sa.Text(), nullable=True))
        batch.add_column(sa.Column("lang", sa.String(length=2), nullable=True))
        batch.add_column(sa.Column("translation", sa.Text(), nullable=True))
        batch.add_column(sa.Column("translated_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("validated_by", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("validated_at", sa.DateTime(), nullable=True))
    op.create_table(
        "hub_requirement_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project", sa.String(length=40), nullable=False),
        sa.Column("number", sa.String(length=10), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("persona", sa.String(length=200), nullable=True),
        sa.Column("function", sa.String(length=200), nullable=True),
        sa.Column("role", sa.String(length=200), nullable=True),
        sa.Column("want", sa.Text(), nullable=True),
        sa.Column("so_that", sa.Text(), nullable=True),
        sa.Column("screen", sa.String(length=300), nullable=True),
        sa.Column("expected", sa.Text(), nullable=True),
        sa.Column("lang", sa.String(length=2), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("""INSERT INTO hub_requirement_history
        (project, number, action, by, at, persona, function, role, want, so_that, screen, reason)
        SELECT project, number,
               CASE WHEN added THEN 'ajoutee' WHEN cancelled_reason IS NOT NULL THEN 'annulee' ELSE 'modifiee' END,
               changed_by, changed_at, persona, function, role, want, so_that, screen, cancelled_reason
        FROM hub_requirement_changes""")


def downgrade() -> None:
    op.drop_table("hub_requirement_history")
    with op.batch_alter_table("hub_requirement_changes") as batch:
        for column in ("validated_at", "validated_by", "translated_at", "translation", "lang", "expected"):
            batch.drop_column(column)
