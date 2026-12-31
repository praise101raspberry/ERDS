"""Add user roles and disable passwords that were stored in plain text

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing users get the least privileged role, except the admin account
    op.add_column(
        "users",
        sa.Column("role", sa.String(20), nullable=False, server_default="responder"),
    )
    op.execute("UPDATE users SET role = 'admin' WHERE username = 'admin'")

    # bcrypt hashes start with $2. Anything else is a plain-text password:
    # "!" matches no password, so the account needs a reset before it can log in.
    op.execute(
        "UPDATE users SET hashed_password = '!' WHERE hashed_password NOT LIKE '$2%'"
    )


def downgrade() -> None:
    # The plain-text passwords are deliberately not restored
    op.drop_column("users", "role")
