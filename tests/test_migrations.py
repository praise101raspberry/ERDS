from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app.auth.security import hash_password


@pytest.fixture
def migration(tmp_path, monkeypatch):
    """Alembic pointed at an empty temporary database."""

    engine = create_engine(f"sqlite:///{tmp_path}/migration.db")
    monkeypatch.setattr("app.database.database.engine", engine)
    yield Config(Path(__file__).parents[1] / "alembic.ini"), engine
    engine.dispose()


def test_migrations_match_the_models(migration):
    config, _ = migration

    command.upgrade(config, "head")
    command.check(config)


def test_role_migration_keeps_users_and_disables_plain_text_passwords(migration):
    config, engine = migration
    hashed = hash_password("Admin-password")

    command.upgrade(config, "0001")

    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (username, email, hashed_password) "
                "VALUES ('admin', 'a@x', :hashed), ('old', 'b@x', 'plain')"
            ),
            {"hashed": hashed},
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT username, role, hashed_password FROM users ORDER BY id")
        ).all()

    assert rows == [("admin", "admin", hashed), ("old", "responder", "!")]
