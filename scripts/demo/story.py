"""Plays the guards and callers, through the same API as the real apps."""

import math
import random

from scripts.demo.data import (
    BASE,
    CALLOUTS,
    GUARD,
    GUARD_VEHICLE,
    OPENING,
    OPERATOR,
    PHONE_USERS,
    UNITS,
)

TICK_SECONDS = 2

# Counted in ticks
BEFORE_LEAVING = 2
ON_SCENE = 20
BETWEEN_CALLOUTS = 25

# Degrees a tick. Faster than real driving, so that nobody has to wait
RESPONDING = 0.0009

# Someone trying the demo may be far away, so nobody drives longer than this
LONGEST_DRIVE = 25
PATROLLING = 0.0002
PATROL_RADIUS = 0.018

# New calls stop while this many wait for a unit
MAX_WAITING = 2


def move(start: tuple, target: tuple, step: float) -> tuple:
    distance = math.dist(start, target)

    if distance <= step:
        return target

    return tuple(a + (b - a) * step / distance for a, b in zip(start, target))


class Guard:
    def __init__(self, story, username: str, position: tuple):
        self.story = story
        self.username = username
        self.position = position
        self.corner = position
        self.status = None
        self.waited = 0
        self.speed = RESPONDING

    def patrol(self) -> None:
        if self.position == self.corner:
            self.corner = tuple(
                centre + random.uniform(-PATROL_RADIUS, PATROL_RADIUS)
                for centre in BASE
            )

        self.position = move(self.position, self.corner, PATROLLING)

    def tick(self) -> None:
        # Leave the vehicle to them, instead of dragging it back
        if self.username == GUARD and self.has_a_real_phone():
            return

        answer = self.story.send("GET", "/me/assignment", self.username)
        assignment = answer.json()["assignment"] if answer.is_success else None
        status = assignment and (assignment["id"], assignment["status"])

        self.waited = self.waited + 1 if status == self.status else 0
        self.status = status

        if assignment is None:
            self.patrol()
        else:
            self.respond(assignment)

        self.story.send("POST", "/tracker/location", self.username, {
            "latitude": self.position[0], "longitude": self.position[1]
        })

    def has_a_real_phone(self) -> bool:
        """Whether somebody is sharing the location of this guard's vehicle."""

        answer = self.story.send("GET", "/vehicles/", OPERATOR)

        return answer.is_success and any(
            vehicle["call_sign"] == GUARD_VEHICLE
            and (vehicle["latitude"], vehicle["longitude"]) != self.position
            for vehicle in answer.json()
        )

    def respond(self, assignment: dict) -> None:
        incident = assignment["incident"]
        scene = self.position

        if incident["latitude"] is not None:
            scene = (incident["latitude"], incident["longitude"])

        status = assignment["status"]
        done = None

        if status == "Assigned":
            self.speed = max(
                RESPONDING, math.dist(self.position, scene) / LONGEST_DRIVE
            )
            done = "En Route" if self.waited >= BEFORE_LEAVING else None
        elif status == "En Route":
            self.position = move(self.position, scene, self.speed)
            done = "On Scene" if self.position == scene else None
        elif status == "On Scene" and self.waited >= ON_SCENE:
            done = "Cleared"

        # The person showing the demo presses the buttons for this one
        if done and self.username != GUARD:
            self.story.send(
                "PUT", f"/me/assignments/{assignment['id']}/status",
                self.username, {"status": done},
            )


class Story:
    def __init__(self, client, password: str, phone_password: str):
        self.client = client
        self.password = password
        self.phone_password = phone_password
        self.tokens = {}
        self.ticks = 0
        self.next_callout = len(OPENING)
        self.guards = [
            Guard(self, login, position)
            for _, _, login, position in UNITS.values()
        ]

    def send(self, method: str, path: str, username: str, body: dict | None = None):
        """Make a request as this user, logging in first when needed."""

        for _ in range(2):
            if username not in self.tokens:
                password = (
                    self.phone_password if username in PHONE_USERS else self.password
                )
                login = self.client.post("/auth/login", json={
                    "username": username, "password": password
                })

                if not login.is_success:
                    return login

                self.tokens[username] = login.json()["access_token"]

            response = self.client.request(
                method, path, json=body,
                headers={"Authorization": f"Bearer {self.tokens[username]}"},
            )

            if response.status_code != 401:
                break

            self.tokens.pop(username)

        # Refusals are normal: the person showing the demo may have been first
        return response

    def tick(self) -> None:
        self.ticks += 1

        for guard in self.guards:
            guard.tick()

        incidents = self.send("GET", "/incidents/?active=true", OPERATOR)

        if not incidents.is_success:
            return

        self.close_finished(incidents.json())
        waiting = [i for i in incidents.json() if i["status"] == "New"]

        if self.ticks % BETWEEN_CALLOUTS == 0 and len(waiting) < MAX_WAITING:
            self.log_callout()

    def close_finished(self, incidents: list[dict]) -> None:
        active = self.send("GET", "/assignments/?active=true", OPERATOR)

        if not active.is_success:
            return

        attended = {unit["incident_id"] for unit in active.json()}

        for incident in incidents:
            if incident["status"] == "On Scene" and incident["id"] not in attended:
                fields = (
                    "caller_name", "caller_phone", "priority", "address", "description"
                )
                self.send("PUT", f"/incidents/{incident['id']}", OPERATOR, {
                    **{field: incident[field] or "" for field in fields},
                    "status": "Closed",
                })

    def log_callout(self) -> None:
        kind, priority, caller, address, description, position = CALLOUTS[
            self.next_callout % len(CALLOUTS)
        ]
        self.next_callout += 1

        self.send("POST", "/incidents/", OPERATOR, {
            "incident_type": kind,
            "priority": priority,
            "caller_name": caller,
            "caller_phone": "",
            "address": address,
            "description": description,
            "latitude": position[0],
            "longitude": position[1],
        })
