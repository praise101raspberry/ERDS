"""Add subscribers, and link the alerts they send to incidents

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "subscribers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("address", sa.String(200), nullable=False),
        sa.Column("latitude", sa.Float()),
        sa.Column("longitude", sa.Float()),
        sa.Column("notes", sa.String(250), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), unique=True),
    )

    # Batch mode, because SQLite cannot add constraints to an existing table
    with op.batch_alter_table("incidents") as batch:
        batch.add_column(sa.Column("subscriber_id", sa.Integer()))
        batch.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True)))
        batch.create_foreign_key(
            "incidents_subscriber_id_fkey", "subscribers", ["subscriber_id"], ["id"]
        )

    op.create_index("ix_incidents_subscriber_id", "incidents", ["subscriber_id"])


def downgrade() -> None:
    op.drop_index("ix_incidents_subscriber_id", "incidents")

    with op.batch_alter_table("incidents") as batch:
        batch.drop_constraint("incidents_subscriber_id_fkey", type_="foreignkey")
        batch.drop_column("cancelled_at")
        batch.drop_column("subscriber_id")

    op.drop_table("subscribers")
