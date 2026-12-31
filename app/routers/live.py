import asyncio
import time

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.auth.dependencies import DISPATCHER_ROLES
from app.auth.jwt_handler import verify_access_token
from app.dependencies.database import get_db
from app.models.user import User
from app.services import live

router = APIRouter(tags=["Live updates"])

SESSION_EXPIRED = 4401


def find_role(username: str, db: Session) -> str | None:
    user = db.query(User).filter(User.username == username).first()
    role = user.role if user else None

    # Give the database connection back: the socket stays open for a long time
    db.close()

    return role


async def send_updates(websocket: WebSocket, queue: asyncio.Queue) -> None:
    while True:
        await websocket.send_json(await queue.get())


@router.websocket("/live")
async def live_updates(websocket: WebSocket, db: Session = Depends(get_db)):
    """Stream changes to a dispatcher console until its login expires.

    The token goes in the Authorization header, as for every other request.
    """

    scheme, _, token = websocket.headers.get("authorization", "").partition(" ")
    payload = verify_access_token(token) if scheme.lower() == "bearer" else None

    if (
        payload is None
        or await run_in_threadpool(find_role, payload.get("sub"), db)
        not in DISPATCHER_ROLES
    ):
        # Closing before accepting refuses the connection with a 403
        await websocket.close()
        return

    # Listen before accepting, so nothing is missed once the console is connected
    queue = live.connect()
    sender = None

    try:
        await websocket.accept()
        sender = asyncio.create_task(send_updates(websocket, queue))

        async with asyncio.timeout(payload["exp"] - time.time()):
            while True:
                # Consoles send nothing: this waits for them to disconnect
                await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except TimeoutError:
        await websocket.close(SESSION_EXPIRED)
    finally:
        live.disconnect(queue)

        if sender:
            sender.cancel()
