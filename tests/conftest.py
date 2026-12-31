import os
import tempfile

# Set before the app is imported, so tests can never reach the database in .env
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Keep the desktop app from touching the preferences of whoever runs the tests
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="erds-tests-")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.jwt_handler import create_access_token
from app.auth.security import hash_password, password_mark
from app.database.database import Base
from app.dependencies.database import get_db
from app.main import app
from app.models.user import User
from app.services import login_limiter

PASSWORD = "correct-horse"

# Hashing is slow by design, so do it once
PASSWORD_HASH = hash_password(PASSWORD)


@pytest.fixture(autouse=True)
def forget_failed_logins():
    login_limiter._failures.clear()


@pytest.fixture
def db_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)
    yield sessionmaker(autoflush=False, bind=engine)
    engine.dispose()


@pytest.fixture
def client(db_factory):
    def override_get_db():
        with db_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def add_user(db_factory):
    def add(username, role, hashed_password=None):
        with db_factory() as db:
            user = User(
                username=username,
                email=f"{username}@erds.local",
                hashed_password=hashed_password or PASSWORD_HASH,
                role=role,
            )
            db.add(user)
            db.commit()
            return user.id

    return add


@pytest.fixture
def token_for():
    """Make a token like the one a login gives, for a user made by add_user."""

    # A fixture, because importing this file runs it again, with another hash
    def make(username):
        return create_access_token(
            {"sub": username, "password_mark": password_mark(PASSWORD_HASH)}
        )

    return make


@pytest.fixture
def login(add_user, token_for):
    """Create a user with the given role and return their request headers."""

    def log_in(role):
        add_user(role, role)
        return {"Authorization": f"Bearer {token_for(role)}"}

    return log_in
