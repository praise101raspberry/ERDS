"""Create users and incidents, as they were before migrations were introduced

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
    )
    op.create_index("ix_users_id", "users", ["id"])

    op.create_table(
        "incidents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("incident_number", sa.String(30), nullable=False, unique=True),
        sa.Column("caller_name", sa.String(100), nullable=False),
        sa.Column("caller_phone", sa.String(20)),
        sa.Column("incident_type", sa.String(100), nullable=False),
        sa.Column("priority", sa.String(20), nullable=False),
        sa.Column("address", sa.String(255), nullable=False),
        sa.Column("description", sa.String(500)),
        sa.Column("status", sa.String(30)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_incidents_id", "incidents", ["id"])


def downgrade() -> None:
    op.drop_table("incidents")
    op.drop_table("users")
