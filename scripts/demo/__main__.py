"""Show Siyeza with made-up security callouts. Never touches the real database.

Run from the backend folder: python -m scripts.demo
Add --phone to open the guard's and client's apps on a phone on the same Wi-Fi.
"""

import argparse
import asyncio
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

CONSOLE = Path(__file__).resolve().parents[2] / "desktop" / "demo.py"
USUAL_PORT = 8100


def free_port(host: str, wanted: int = USUAL_PORT) -> int:
    for port in (wanted, 0):
        with socket.socket() as probe:
            try:
                probe.bind((host, port))
            except OSError:
                continue

            return probe.getsockname()[1]


def wifi_address() -> str:
    """This computer's own address on the network. Nothing is sent."""

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
        except OSError:
            sys.exit("Connect this computer to Wi-Fi first, or leave out --phone.")

        return probe.getsockname()[0]


def keep_time_zones() -> None:
    """SQLite forgets that times are in UTC, so say so again when reading them."""

    from sqlalchemy.dialects.sqlite import DATETIME

    read = DATETIME.result_processor

    def result_processor(self, dialect, coltype):
        convert = read(self, dialect, coltype)

        def process(value):
            moment = convert(value)
            return moment and moment.replace(tzinfo=timezone.utc)

        return process

    DATETIME.result_processor = result_processor


def serve(servers: list, doorway: tuple | None) -> None:
    """Run the servers together, as live updates only work within one loop."""

    async def run_all():
        if doorway:
            from scripts.demo.doorway import open_doorway

            # Kept in a variable, or Python could clean it up
            door = await open_doorway(*doorway)

        await asyncio.gather(*(server.serve() for server in servers))

        if doorway:
            door.close()

    asyncio.run(run_all())


def play(
    address: str, password: str, phone_password: str, stop: threading.Event
) -> None:
    import httpx

    from scripts.demo.story import TICK_SECONDS, Story

    with httpx.Client(base_url=address, timeout=10) as client:
        story = Story(client, password, phone_password)

        while not stop.wait(TICK_SECONDS):
            try:
                story.tick()
            except httpx.HTTPError:
                # Try again at the next tick, unless the demo is closing
                pass


def run(folder: str, on_phone: bool) -> int:
    # Set before the app is imported. These win over the settings in .env
    os.environ["DATABASE_URL"] = f"sqlite:///{folder}/demo.db"
    os.environ["SECRET_KEY"] = secrets.token_hex(32)

    # Leaves out the call button: a demo must never phone a real emergency number
    os.environ["CONTROL_ROOM_PHONE"] = ""
    keep_time_zones()

    import uvicorn

    from app.auth.security import hash_password
    from app.database.database import Base, SessionLocal, engine
    from app.main import app
    from scripts.demo.data import CLIENT, GUARD, GUARD_VEHICLE, OPERATOR, seed

    if engine.url.database != f"{folder}/demo.db":
        sys.exit("The demo did not get its own database, so it was not started.")

    # Others on the Wi-Fi could try to log in, so the operator's is never shown
    password = secrets.token_urlsafe(16)
    phone_password = f"siyeza-{secrets.randbelow(9000) + 1000}"

    Base.metadata.create_all(engine)

    with SessionLocal() as db:
        seed(
            db, datetime.now(timezone.utc),
            hash_password(password), hash_password(phone_password),
        )

    def make_server(host, port, **options):
        return uvicorn.Server(
            uvicorn.Config(app, host=host, port=port, log_level="warning", **options)
        )

    # The console uses a private address, that only this computer can reach
    port = free_port("127.0.0.1", 0 if on_phone else USUAL_PORT)
    address = phone_address = f"http://127.0.0.1:{port}"
    servers = [make_server("127.0.0.1", port)]
    doorway = None

    if on_phone:
        from scripts.demo.certificate import certificate_for

        wifi = wifi_address()
        phone_port = free_port("0.0.0.0")
        phone_address = f"https://{wifi}:{phone_port}"
        inside_port = free_port("127.0.0.1", 0)
        servers.append(make_server(
            "127.0.0.1", inside_port, ssl_certfile=str(certificate_for(wifi))
        ))

        def greet(visitor):
            print(f"  >> {visitor} reached this demo.", flush=True)

        doorway = (phone_port, inside_port, phone_address, greet)

    stop = threading.Event()
    serving = threading.Thread(target=serve, args=(servers, doorway))
    playing = threading.Thread(target=play, args=(address, password, phone_password, stop))
    serving.start()

    try:
        while not all(server.started for server in servers):
            if not serving.is_alive():
                sys.exit("The demo server could not start.")
            time.sleep(0.1)

        playing.start()

        print("Siyeza demo. Everything shown is made up.")
        print()
        print(f"  Client's phone  {phone_address}/help/")
        print(f"                  username {CLIENT}, password {phone_password}")
        print("                  Hold HELP, then dispatch a vehicle in the console.")
        print()
        print(f"  Guard's phone   {phone_address}/app/")
        print(f"                  username {GUARD}, password {phone_password}")
        print(f"                  Dispatch {GUARD_VEHICLE} to give this guard a callout.")
        print()

        if on_phone:
            print("  Open these on a phone that is on the same Wi-Fi as this computer.")
            print("  The phone warns that the connection is not private, because this")
            print("  computer made the certificate itself. For this demo, continue:")
            print("    Android  Advanced, then Proceed")
            print("    iPhone   Show Details, then visit this website")
            print("  When a phone gets through, you see \">> ... reached this demo\" here.")
            print(f"  On this computer, use {address}/app/ instead: no warning.")
            print()

        print("  Close the console window to stop.", flush=True)

        return subprocess.call(
            [sys.executable, str(CONSOLE), address, OPERATOR, password]
        )
    finally:
        stop.set()

        for server in servers:
            server.should_exit = True

        for thread in (playing, serving):
            if thread.ident:
                thread.join()

        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.demo")
    parser.add_argument(
        "--phone", action="store_true",
        help="let phones on the same Wi-Fi open the guard's and client's apps",
    )
    options = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="siyeza-demo-") as folder:
        return run(folder, options.phone)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nStopped.")
