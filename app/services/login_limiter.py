"""Slows down password guessing.

Counts failures per computer and username, so guessing cannot lock out the
real person on their own computer. Kept in memory, like the live connections.
"""

import time

from fastapi import HTTPException

MAX_FAILURES = 10
WINDOW_SECONDS = 5 * 60
MAX_TRACKED = 10_000

_failures: dict[tuple[str, str], list[float]] = {}


def _recent(key: tuple[str, str]) -> list[float]:
    oldest = time.monotonic() - WINDOW_SECONDS

    return [moment for moment in _failures.get(key, []) if moment > oldest]


def check(host: str, username: str) -> None:
    if len(_recent((host, username))) >= MAX_FAILURES:
        raise HTTPException(
            status_code=429,
            detail="Too many failed logins. Try again in a few minutes.",
        )


def record_failure(host: str, username: str) -> None:
    if len(_failures) >= MAX_TRACKED:
        # Forget the entry that has been tracked the longest
        _failures.pop(next(iter(_failures)), None)

    key = (host, username)
    _failures[key] = [*_recent(key), time.monotonic()]


def reset(host: str, username: str) -> None:
    _failures.pop((host, username), None)
