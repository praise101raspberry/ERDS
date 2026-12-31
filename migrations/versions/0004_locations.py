"""Add incident and vehicle positions, and link responders to login accounts

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("incidents", "vehicles"):
        op.add_column(table, sa.Column("latitude", sa.Float()))
        op.add_column(table, sa.Column("longitude", sa.Float()))

    op.add_column("vehicles", sa.Column("located_at", sa.DateTime(timezone=True)))

    # Batch mode, because SQLite cannot add constraints to an existing table
    with op.batch_alter_table("responders") as batch:
        batch.add_column(sa.Column("user_id", sa.Integer()))
        batch.create_foreign_key(
            "responders_user_id_fkey", "users", ["user_id"], ["id"]
        )
        batch.create_unique_constraint("responders_user_id_key", ["user_id"])


def downgrade() -> None:
    with op.batch_alter_table("responders") as batch:
        batch.drop_constraint("responders_user_id_key", type_="unique")
        batch.drop_constraint("responders_user_id_fkey", type_="foreignkey")
        batch.drop_column("user_id")

    op.drop_column("vehicles", "located_at")

    for table in ("incidents", "vehicles"):
        op.drop_column(table, "longitude")
        op.drop_column(table, "latitude")
