from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.dependencies.database import get_db


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_health_notices_a_broken_database(client):
    # Nothing listens on port 1
    engine = create_engine("postgresql://nobody@127.0.0.1:1/none")

    def broken_db():
        with sessionmaker(bind=engine)() as db:
            yield db

    client.app.dependency_overrides[get_db] = broken_db
    assert client.get("/health").status_code == 503
