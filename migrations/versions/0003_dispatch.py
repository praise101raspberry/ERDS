"""Add vehicles, responders and assignments

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("call_sign", sa.String(20), nullable=False, unique=True),
        sa.Column("service", sa.String(20), nullable=False),
        sa.Column("in_service", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "responders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("service", sa.String(20), nullable=False),
        sa.Column("on_duty", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id")),
    )
    op.create_index("ix_responders_vehicle_id", "responders", ["vehicle_id"])

    op.create_table(
        "assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "incident_id", sa.Integer(), sa.ForeignKey("incidents.id"), nullable=False
        ),
        sa.Column(
            "vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id"), nullable=False
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("assigned_by", sa.String(50), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("en_route_at", sa.DateTime(timezone=True)),
        sa.Column("on_scene_at", sa.DateTime(timezone=True)),
        sa.Column("cleared_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_assignments_incident_id", "assignments", ["incident_id"])
    op.create_index(
        "uq_assignments_active_vehicle",
        "assignments",
        ["vehicle_id"],
        unique=True,
        postgresql_where=sa.text("cleared_at IS NULL"),
        sqlite_where=sa.text("cleared_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("assignments")
    op.drop_table("responders")
    op.drop_table("vehicles")
