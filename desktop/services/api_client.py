from urllib.parse import urlencode

import requests

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT_SECONDS = 10


class APIError(Exception):
    """A failed request, with a message that can be shown to the user."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


def error_message(response):
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return f"The server reported an error ({response.status_code})."

    if isinstance(detail, list):
        # Validation errors: one entry per invalid field
        return "\n".join(
            f"{str(error['loc'][-1]).replace('_', ' ').capitalize()}: {error['msg']}"
            for error in detail
        )

    return str(detail)


class APIClient:
    """Talks to the backend. The whole app shares one, so it shares one login."""

    def __init__(self):
        self.base_url = BASE_URL
        self.token = None

        # Called when the login has expired. Returns True once logged in again.
        self.on_session_expired = None

    def _send(self, method, path, data):
        headers = {}

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            return requests.request(
                method,
                f"{self.base_url}{path}",
                json=data,
                headers=headers,
                timeout=TIMEOUT_SECONDS,
            )
        except requests.RequestException as error:
            raise APIError("Cannot reach the server.") from error

    def _request(self, method, path, data=None):
        response = self._send(method, path, data)

        # A 401 from /auth/ is a failed login, not an expired session
        if response.status_code == 401 and not path.startswith("/auth/"):
            self.token = None

            if self.on_session_expired and self.on_session_expired():
                response = self._send(method, path, data)

        if not response.ok:
            raise APIError(error_message(response), response.status_code)

        return response.json() if response.content else None

    def login(self, username, password):
        """Log in and return the user's details."""

        self.token = None

        data = self._request(
            "POST",
            "/auth/login",
            {
                "username": username,
                "password": password
            }
        )

        self.token = data["access_token"]

        return self._request("GET", "/auth/me")

    def logout(self):
        self.token = None

    def get_incidents(self):
        return self._request("GET", "/incidents/")

    def get_active_incidents(self):
        return self._request("GET", "/incidents/?active=true")

    def create_incident(self, incident):
        return self._request("POST", "/incidents/", incident)

    def update_incident(self, incident_id, data):
        return self._request("PUT", f"/incidents/{incident_id}", data)

    def get_map_incidents(self):
        return self._request("GET", "/map/incidents")

    def get_vehicles(self):
        return self._request("GET", "/vehicles/")

    def create_vehicle(self, data):
        return self._request("POST", "/vehicles/", data)

    def update_vehicle(self, vehicle_id, data):
        return self._request("PUT", f"/vehicles/{vehicle_id}", data)

    def get_responders(self):
        return self._request("GET", "/responders/")

    def get_available_logins(self):
        return self._request("GET", "/responders/available-logins")

    def create_responder(self, data):
        return self._request("POST", "/responders/", data)

    def update_responder(self, responder_id, data):
        return self._request("PUT", f"/responders/{responder_id}", data)

    def get_subscribers(self):
        return self._request("GET", "/subscribers/")

    def get_available_subscriber_logins(self):
        return self._request("GET", "/subscribers/available-logins")

    def create_subscriber(self, data):
        return self._request("POST", "/subscribers/", data)

    def update_subscriber(self, subscriber_id, data):
        return self._request("PUT", f"/subscribers/{subscriber_id}", data)

    def get_active_assignments(self):
        return self._request("GET", "/assignments/?active=true")

    def dispatch(self, incident_id, vehicle_ids):
        return self._request(
            "POST",
            "/assignments/",
            {"incident_id": incident_id, "vehicle_ids": vehicle_ids}
        )

    def set_assignment_status(self, assignment_id, status):
        return self._request(
            "PUT", f"/assignments/{assignment_id}/status", {"status": status}
        )

    def find_address(self, address):
        return self._request("POST", "/geocode/", {"address": address})

    def get_dashboard(self):
        return self._request("GET", "/dashboard")

    def get_report(self, start, end):
        period = urlencode({"start": start.isoformat(), "end": end.isoformat()})

        return self._request("GET", f"/reports?{period}")

    def change_password(self, data):
        # Changing the password ends every login, so continue with the new one
        self.token = self._request("PUT", "/auth/password", data)["access_token"]

    def get_users(self):
        return self._request("GET", "/api/v1/users")

    def create_user(self, data):
        return self._request("POST", "/api/v1/users", data)

    def change_role(self, user_id, data):
        return self._request("PUT", f"/api/v1/users/{user_id}/role", data)

    def reset_password(self, user_id, data):
        return self._request("PUT", f"/api/v1/users/{user_id}/password", data)
