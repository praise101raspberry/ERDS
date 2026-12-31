import asyncio
import time

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.auth.dependencies import DISPATCHER_ROLES, find_token_user
from app.auth.jwt_handler import verify_access_token
from app.dependencies.database import get_db
from app.services import live

router = APIRouter(tags=["Live updates"])

SESSION_EXPIRED = 4401


def find_role(payload: dict, db: Session) -> str | None:
    user = find_token_user(payload, db)
    role = user.role if user else None

    # Give the database connection back: the socket stays open for a long time
    db.close()

    return role


async def send_updates(websocket: WebSocket, queue: asyncio.Queue) -> None:
    while (message := await queue.get()) is not live.LOGGED_OUT:
        await websocket.send_json(message)

    await websocket.close(SESSION_EXPIRED)


@router.websocket("/live")
async def live_updates(websocket: WebSocket, db: Session = Depends(get_db)):
    """Stream changes to a dispatcher console until its login ends.

    The token goes in the Authorization header, as for every other request.
    """

    scheme, _, token = websocket.headers.get("authorization", "").partition(" ")
    payload = verify_access_token(token) if scheme.lower() == "bearer" else None

    # Closing before accepting refuses the connection with a 403
    if payload is None:
        await websocket.close()
        return

    # Listen before checking the login, so neither a change nor a password reset
    # is missed. Nothing is sent until the connection is accepted.
    queue = live.connect(payload.get("sub"))
    sender = None

    try:
        if await run_in_threadpool(find_role, payload, db) not in DISPATCHER_ROLES:
            await websocket.close()
            return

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
