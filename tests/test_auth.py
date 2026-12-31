import re

import pytest

from app.auth.jwt_handler import create_access_token
from app.routers import auth
from app.services import login_limiter
from tests.conftest import PASSWORD

INCIDENT = {
    "caller_name": "Test Caller",
    "caller_phone": "0000000000",
    "incident_type": "Fire",
    "priority": "High",
    "address": "1 Test Street",
    "description": "",
}
VEHICLE = {"call_sign": "AMB-1", "service": "EMS"}
RESPONDER = {"full_name": "Test Medic", "phone": "", "service": "EMS"}
LOCATION = {"latitude": -25.7, "longitude": 28.2}
NEW_USER = {"username": "new", "email": "new@example.com", "password": PASSWORD}

STAFF = {"admin", "dispatcher"}
EVERYONE = STAFF | {"responder", "subscriber"}
SUBSCRIBER = {
    "full_name": "Test Client", "phone": "000", "address": "1 Test Street"
}

ROUTES = [
    ("GET", "/incidents/", None, STAFF),
    ("POST", "/incidents/", INCIDENT, STAFF),
    ("GET", "/incidents/1", None, STAFF),
    ("PUT", "/incidents/1", {**INCIDENT, "status": "Closed"}, STAFF),
    ("GET", "/map/incidents", None, STAFF),
    ("POST", "/geocode/", {"address": "Church Square"}, STAFF),
    ("POST", "/tracker/location", LOCATION, EVERYONE),
    ("GET", "/auth/me", None, EVERYONE),
    ("GET", "/api/v1/users", None, {"admin"}),
    ("POST", "/api/v1/users", NEW_USER, {"admin"}),
    ("PUT", "/api/v1/users/99/password", {"password": PASSWORD}, {"admin"}),
    ("PUT", "/api/v1/users/99/role", {"role": "admin"}, {"admin"}),
    ("PUT", "/auth/password",
     {"current_password": "wrong", "new_password": PASSWORD}, EVERYONE),
    ("GET", "/me/assignment", None, EVERYONE),
    ("PUT", "/me/assignments/1/status", {"status": "En Route"}, EVERYONE),
    ("GET", "/dashboard", None, STAFF),
    ("GET", "/reports?start=2026-01-01T00:00:00Z&end=2026-02-01T00:00:00Z",
     None, STAFF),
    ("GET", "/vehicles/", None, STAFF),
    ("POST", "/vehicles/", VEHICLE, STAFF),
    ("PUT", "/vehicles/1", VEHICLE, STAFF),
    ("GET", "/responders/", None, STAFF),
    ("GET", "/responders/available-logins", None, STAFF),
    ("POST", "/responders/", RESPONDER, STAFF),
    ("PUT", "/responders/1", RESPONDER, STAFF),
    ("GET", "/subscribers/", None, STAFF),
    ("GET", "/subscribers/available-logins", None, STAFF),
    ("POST", "/subscribers/", SUBSCRIBER, STAFF),
    ("PUT", "/subscribers/1", SUBSCRIBER, STAFF),
    ("GET", "/alerts/mine", None, {"subscriber"}),
    ("POST", "/alerts/", {"kind": "panic"}, {"subscriber"}),
    ("PUT", "/alerts/location", {**LOCATION, "accuracy": 5}, {"subscriber"}),
    ("PUT", "/alerts/cancel", None, {"subscriber"}),
    ("GET", "/assignments/", None, STAFF),
    ("POST", "/assignments/", {"incident_id": 1, "vehicle_ids": [1]}, STAFF),
    ("PUT", "/assignments/1/status", {"status": "En Route"}, STAFF),
]


@pytest.mark.parametrize("method, path, body, allowed", ROUTES)
def test_route_permissions(
    client, login, monkeypatch, method, path, body, allowed
):
    # Tests must never contact the real address lookup
    monkeypatch.setattr("app.routers.geocode.find_address", lambda address: [])

    assert client.request(method, path, json=body).status_code == 401

    for role in EVERYONE:
        status = client.request(method, path, json=body, headers=login(role)).status_code
        assert (status not in (401, 403)) == (role in allowed), (role, status)


def test_every_route_is_covered(client):
    """A new route must be added to ROUTES, or listed here as public."""

    public = {("GET", "/"), ("GET", "/health"), ("POST", "/auth/login"),
              ("POST", "/auth/refresh")}

    found = {
        (method.upper(), re.sub(r"{\w+}", "ID", path))
        for path, methods in client.get("/openapi.json").json()["paths"].items()
        for method in methods
    }
    covered = {
        (method, re.sub(r"/\d+", "/ID", path.partition("?")[0]))
        for method, path, _, _ in ROUTES
    }

    assert found == covered | public


def test_public_registration_is_closed(client):
    assert client.post("/auth/register", json=NEW_USER).status_code == 404


def test_login_rejects_bad_credentials(client, add_user):
    add_user("someone", "dispatcher")
    add_user("disabled", "responder", hashed_password="!")

    for username, password in [
        ("someone", "wrong"), ("nobody", PASSWORD), ("disabled", "!"),
    ]:
        response = client.post(
            "/auth/login", json={"username": username, "password": password}
        )
        assert response.status_code == 401


def test_admin_creates_user_who_can_log_in(client, login):
    admin = login("admin")

    created = client.post(
        "/api/v1/users", json={**NEW_USER, "role": "dispatcher"}, headers=admin
    )
    assert created.status_code == 201
    assert created.json()["role"] == "dispatcher"
    assert "password" not in created.text

    credentials = {"username": "new", "password": PASSWORD}
    assert client.post("/auth/login", json=credentials).status_code == 200
    assert client.post("/api/v1/users", json=NEW_USER, headers=admin).status_code == 409


def test_admin_resets_password(client, login, add_user):
    user_id = add_user("disabled", "responder", hashed_password="!")

    response = client.put(
        f"/api/v1/users/{user_id}/password",
        json={"password": "brand-new-pass"},
        headers=login("admin"),
    )
    assert response.status_code == 204

    credentials = {"username": "disabled", "password": "brand-new-pass"}
    assert client.post("/auth/login", json=credentials).status_code == 200


@pytest.mark.parametrize("password", ["short", "x" * 73])
def test_unsuitable_passwords_are_rejected(client, login, password):
    response = client.post(
        "/api/v1/users", json={**NEW_USER, "password": password}, headers=login("admin")
    )
    assert response.status_code == 422


def test_change_own_password(client, login):
    headers = login("responder")

    def change(current):
        return client.put(
            "/auth/password",
            json={"current_password": current, "new_password": "brand-new-pass"},
            headers=headers,
        )

    assert change("wrong").status_code == 400
    assert client.get("/auth/me", headers=headers).status_code == 200

    changed = change(PASSWORD)
    assert changed.status_code == 200

    # Other devices are logged out, and this one continues with a new login
    assert client.get("/auth/me", headers=headers).status_code == 401
    new = {"Authorization": f"Bearer {changed.json()['access_token']}"}
    assert client.get("/auth/me", headers=new).status_code == 200
    assert client.post("/auth/refresh", headers=new).status_code == 200

    for password, status in ((PASSWORD, 401), ("brand-new-pass", 200)):
        credentials = {"username": "responder", "password": password}
        assert client.post("/auth/login", json=credentials).status_code == status


def test_admin_changes_roles_but_not_their_own(client, login):
    admin, other = login("admin"), login("responder")
    assert client.get("/incidents/", headers=other).status_code == 403

    ids = {
        user["username"]: user["id"]
        for user in client.get("/api/v1/users", headers=admin).json()
    }

    def change(username):
        return client.put(
            f"/api/v1/users/{ids[username]}/role",
            json={"role": "dispatcher"},
            headers=admin,
        ).status_code

    assert change("responder") == 200
    assert client.get("/incidents/", headers=other).status_code == 200
    assert change("admin") == 409


def test_refresh_extends_a_login(client, add_user, token_for, monkeypatch):
    user_id = add_user("someone", "responder")
    add_user("admin", "admin")
    credentials = {"username": "someone", "password": PASSWORD}
    first = client.post("/auth/login", json=credentials).json()["access_token"]

    def refresh(token):
        return client.post(
            "/auth/refresh", headers={"Authorization": f"Bearer {token}"}
        )

    second = refresh(first).json()["access_token"]
    assert refresh(second).status_code == 200

    # Not without a token, and not with one that did not come from a login
    assert client.post("/auth/refresh").status_code == 401
    assert refresh(create_access_token({"sub": "someone"})).status_code == 401

    # Not longer than one shift, however often it is refreshed
    with monkeypatch.context() as patch:
        patch.setattr(auth, "MAX_LOGIN_SECONDS", -1)
        assert refresh(second).status_code == 401

    def me(token):
        return client.get(
            "/auth/me", headers={"Authorization": f"Bearer {token}"}
        ).status_code

    assert me(second) == 200

    # Not after the password was reset, which ends the login at once
    client.put(
        f"/api/v1/users/{user_id}/password",
        json={"password": "brand-new-pass"},
        headers={"Authorization": f"Bearer {token_for('admin')}"},
    )
    assert refresh(second).status_code == 401
    assert me(second) == 401


def test_password_guessing_is_slowed_down(client, add_user, monkeypatch):
    monkeypatch.setattr(login_limiter, "MAX_FAILURES", 3)
    add_user("someone", "dispatcher")
    add_user("other", "dispatcher")

    def log_in(username, password):
        return client.post(
            "/auth/login", json={"username": username, "password": password}
        ).status_code

    # Succeeding starts the count again
    for _ in range(login_limiter.MAX_FAILURES - 1):
        assert log_in("someone", "wrong") == 401
    assert log_in("someone", PASSWORD) == 200

    for _ in range(login_limiter.MAX_FAILURES):
        assert log_in("someone", "wrong") == 401
    assert log_in("someone", PASSWORD) == 429
    assert log_in("other", PASSWORD) == 200

    monkeypatch.setattr(login_limiter, "WINDOW_SECONDS", 0)
    assert log_in("someone", PASSWORD) == 200
