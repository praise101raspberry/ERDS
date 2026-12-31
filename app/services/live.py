"""Tells connected dispatcher consoles when something changes.

Connections are held in this process, so run the server with a single worker.
"""

import asyncio

from fastapi import Request

MAX_WAITING = 100

CHANGED = {"type": "changed"}

# Tells a connection to close, because its login has ended
LOGGED_OUT = None

# Each console's waiting messages, and the username it is logged in as
_consoles: dict[asyncio.Queue, str] = {}


def connect(username: str) -> asyncio.Queue:
    queue = asyncio.Queue(MAX_WAITING)
    _consoles[queue] = username

    return queue


def disconnect(queue: asyncio.Queue) -> None:
    _consoles.pop(queue, None)


def replace_waiting(queue: asyncio.Queue, message: dict | None) -> None:
    while not queue.empty():
        queue.get_nowait()

    queue.put_nowait(message)


async def end_sessions(username: str) -> None:
    """Disconnect a user's consoles after their password has changed."""

    for queue in [q for q, name in _consoles.items() if name == username]:
        disconnect(queue)
        replace_waiting(queue, LOGGED_OUT)


async def broadcast(message: dict) -> None:
    for queue in _consoles:
        if queue.full():
            # Too far behind: replace the backlog with one "reload everything"
            replace_waiting(queue, CHANGED)
        else:
            queue.put_nowait(message)


async def announce_changes(request: Request):
    """Router dependency: after a successful change, tell every console to reload."""

    yield

    if request.method != "GET":
        await broadcast(CHANGED)
