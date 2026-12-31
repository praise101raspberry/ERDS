"""Turns an address into map positions, using OpenStreetMap's Nominatim."""

import time
from functools import lru_cache
from threading import Lock

import httpx
from fastapi import HTTPException

from app.core.config import GEOCODER_COUNTRY, GEOCODER_URL

# The public server allows one request per second and asks for results to be cached
SECONDS_BETWEEN_REQUESTS = 1

_lock = Lock()
_last_request = 0.0


@lru_cache(maxsize=1000)
def _search(address: str) -> tuple[dict, ...]:
    global _last_request

    with _lock:
        wait = _last_request + SECONDS_BETWEEN_REQUESTS - time.monotonic()

        if wait > 0:
            time.sleep(wait)

        _last_request = time.monotonic()

    response = httpx.get(
        GEOCODER_URL,
        params={
            "q": address,
            "format": "jsonv2",
            "limit": 5,
            "countrycodes": GEOCODER_COUNTRY,
        },
        headers={"User-Agent": "dispatch-console/0.1"},
        timeout=5,
    )
    response.raise_for_status()

    return tuple(
        {
            "name": match["display_name"],
            "latitude": float(match["lat"]),
            "longitude": float(match["lon"]),
        }
        for match in response.json()
    )


def find_address(address: str) -> list[dict]:
    if not GEOCODER_URL:
        raise HTTPException(
            status_code=503,
            detail="Address lookup is switched off. Click the map instead.",
        )

    try:
        return list(_search(address))
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=502,
            detail="Address lookup is not available. Click the map instead.",
        )
