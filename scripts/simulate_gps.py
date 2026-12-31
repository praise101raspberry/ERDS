"""Drive a vehicle around Pretoria, to try live tracking without a phone.

Run from the backend folder: python -m scripts.simulate_gps <responder username>
"""

import argparse
import math
import sys
import time
from getpass import getpass

import httpx

CENTER = (-25.7479, 28.2293)
RADIUS = 0.01
POINTS_PER_LAP = 60


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("username")
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    parser.add_argument("--seconds", type=float, default=2, help="between positions")
    options = parser.parse_args()

    with httpx.Client(base_url=options.server) as client:
        login = client.post("/auth/login", json={
            "username": options.username,
            "password": getpass(f"Password for {options.username}: "),
        })

        if login.is_error:
            sys.exit(login.json()["detail"])

        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        print("Sending positions. Press Ctrl+C to stop.")
        step = 0

        while True:
            angle = 2 * math.pi * step / POINTS_PER_LAP
            response = client.post("/tracker/location", json={
                "latitude": CENTER[0] + RADIUS * math.sin(angle),
                "longitude": CENTER[1] + RADIUS * math.cos(angle),
            })

            if response.is_error:
                sys.exit(response.json()["detail"])

            step += 1
            time.sleep(options.seconds)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
    except httpx.ConnectError:
        sys.exit("Cannot reach the ERDS server.")
