"""Tells connected dispatcher consoles when something changes.

Connections are held in this process, so run the server with a single worker.
"""

import asyncio

from fastapi import Request

MAX_WAITING = 100

CHANGED = {"type": "changed"}

_consoles: set[asyncio.Queue] = set()


def connect() -> asyncio.Queue:
    queue = asyncio.Queue(MAX_WAITING)
    _consoles.add(queue)

    return queue


def disconnect(queue: asyncio.Queue) -> None:
    _consoles.discard(queue)


async def broadcast(message: dict) -> None:
    for queue in _consoles:
        if queue.full():
            # Too far behind: replace the backlog with one "reload everything"
            while not queue.empty():
                queue.get_nowait()

            queue.put_nowait(CHANGED)
        else:
            queue.put_nowait(message)


async def announce_changes(request: Request):
    """Router dependency: after a successful change, tell every console to reload."""

    yield

    if request.method != "GET":
        await broadcast(CHANGED)
