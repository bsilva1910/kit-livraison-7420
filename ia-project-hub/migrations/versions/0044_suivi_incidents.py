"""The follow-up of the incidents: category, state, priority, who, resolution, and their work notes

Revision ID: 0044
Revises: 0043
Create Date: 2026-12-07

Bruno, 07/12/2026: « il faut avoir une gestion pour la création d'incidents pour avoir un suivi propre. In fine ils devront
aller dans ServiceNow ». Columns that accept nothing or have a default, one new table; the incidents kept until now are
given a category, a state and a priority (incidents.category_of, the same table here), nothing else changed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None

TEXTS = (
    ("origin", 20, "veilleur"),
    ("category", 20, "autre"),
    ("state", 20, "nouveau"),
    ("project", 100, ""),
    ("opened_by", 200, ""),
    ("opened_by_name", 200, ""),
    ("assigned_to", 200, ""),
    ("assigned_name", 200, ""),
    ("title", 200, ""),
    ("resolution_code", 20, ""),
    ("resolved_by", 200, ""),
    ("validated_by", 200, ""),
    ("path", 300, ""),
    ("version", 40, ""),
)
NUMBERS = (("impact", "3"), ("urgency", "3"), ("priority", "5"))


def upgrade() -> None:
    for name, size, default in TEXTS:
        op.add_column("hub_incidents", sa.Column(name, sa.String(length=size), nullable=False, server_default=default))
    for name, default in NUMBERS:
        op.add_column("hub_incidents", sa.Column(name, sa.Integer(), nullable=False, server_default=default))
    op.add_column("hub_incidents", sa.Column("resolution_note", sa.Text(), nullable=False, server_default=""))
    op.add_column("hub_incidents", sa.Column("resolved_at", sa.DateTime(), nullable=True))
    op.add_column("hub_incidents", sa.Column("validated_at", sa.DateTime(), nullable=True))
    op.create_table(
        "hub_incident_notes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.Integer(), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("by", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("kind", sa.String(length=20), nullable=False, server_default="note"),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
    )
    op.create_index("ix_hub_incident_notes_incident_id", "hub_incident_notes", ["incident_id"])
    op.execute(
        "UPDATE hub_incidents SET title = name,"
        " category = CASE WHEN kind = 'modele' THEN 'modele_ia'"
        " WHEN cause IN ('injoignable', 'pas-demarre', 'http') THEN 'disponibilite'"
        " WHEN cause = 'lente' THEN 'performance' WHEN cause = 'environnement' THEN 'deploiement'"
        " WHEN cause = 'degradee' THEN 'erreur' ELSE 'autre' END,"
        " origin = CASE WHEN kind = 'modele' THEN 'passerelle' ELSE 'veilleur' END,"
        " state = CASE WHEN ended_at IS NULL THEN 'nouveau' ELSE 'resolu' END,"
        " resolved_at = ended_at,"
        " resolved_by = CASE WHEN ended_at IS NULL THEN '' ELSE closed_by END,"
        " resolution_code = CASE WHEN ended_at IS NULL THEN '' WHEN closed_by IN ('veilleur', 'IA Hub') THEN 'revenu_seul'"
        " ELSE 'corrige' END,"
        " opened_by = CASE WHEN kind = 'modele' THEN 'passerelle' ELSE 'veilleur' END"
    )
    op.execute("UPDATE hub_incidents SET impact = 1, urgency = 1, priority = 1 WHERE env IN ('prod', '') AND kind <> 'modele'")
    op.execute("UPDATE hub_incidents SET impact = 2, urgency = 1, priority = 2 WHERE kind = 'modele'")
    op.execute("UPDATE hub_incidents SET impact = 2, urgency = 2, priority = 3 WHERE env NOT IN ('prod', '') AND kind <> 'modele'")


def downgrade() -> None:
    op.drop_index("ix_hub_incident_notes_incident_id", table_name="hub_incident_notes")
    op.drop_table("hub_incident_notes")
    for name in ("validated_at", "resolved_at", "resolution_note"):
        op.drop_column("hub_incidents", name)
    for name, _ in reversed(NUMBERS):
        op.drop_column("hub_incidents", name)
    for name, _, _ in reversed(TEXTS):
        op.drop_column("hub_incidents", name)
