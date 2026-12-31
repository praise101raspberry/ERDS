"""Show Siyeza with made-up security callouts. Never touches the real database.

Run from the backend folder: python -m scripts.demo
"""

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
PASSWORD = "siyeza-demo"
USUAL_PORT = 8100


def free_port() -> int:
    for port in (USUAL_PORT, 0):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue

            return probe.getsockname()[1]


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


def play(address: str, stop: threading.Event) -> None:
    import httpx

    from scripts.demo.story import TICK_SECONDS, Story

    with httpx.Client(base_url=address, timeout=10) as client:
        story = Story(client, PASSWORD)

        while not stop.wait(TICK_SECONDS):
            try:
                story.tick()
            except httpx.HTTPError:
                # Try again at the next tick, unless the demo is closing
                pass


def run(folder: str) -> int:
    # Set before the app is imported. These win over the settings in .env
    os.environ["DATABASE_URL"] = f"sqlite:///{folder}/demo.db"
    os.environ["SECRET_KEY"] = secrets.token_hex(32)
    keep_time_zones()

    import uvicorn

    from app.auth.security import hash_password
    from app.database.database import Base, SessionLocal, engine
    from app.main import app
    from scripts.demo.data import GUARD, GUARD_VEHICLE, OPERATOR, seed

    if engine.url.database != f"{folder}/demo.db":
        sys.exit("The demo did not get its own database, so it was not started.")

    Base.metadata.create_all(engine)

    with SessionLocal() as db:
        seed(db, datetime.now(timezone.utc), hash_password(PASSWORD))

    port = free_port()
    address = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    stop = threading.Event()
    serving = threading.Thread(target=server.run)
    playing = threading.Thread(target=play, args=(address, stop))
    serving.start()

    try:
        while not server.started:
            if not serving.is_alive():
                sys.exit("The demo server could not start.")
            time.sleep(0.1)

        playing.start()

        print("Siyeza demo. Everything shown is made up.")
        print(f"  Guard's phone: {address}/app/")
        print(f"                 username {GUARD}, password {PASSWORD}")
        print(f"                 Dispatch {GUARD_VEHICLE} to give this guard a callout.")
        print("  Close the console window to stop.", flush=True)

        return subprocess.call([sys.executable, str(CONSOLE), address, OPERATOR, PASSWORD])
    finally:
        stop.set()
        server.should_exit = True

        for thread in (playing, serving):
            if thread.ident:
                thread.join()

        engine.dispose()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="siyeza-demo-") as folder:
        return run(folder)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nStopped.")
