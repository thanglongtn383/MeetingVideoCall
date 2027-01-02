import asyncio
import json

import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.database import SessionLocal
from app.realtime import hub
from app.security import decode_token
from app.session_service import session_is_active

router = APIRouter(tags=["realtime"])

AUTH_TIMEOUT_SECONDS = 10
UNAUTHORIZED = 4401


async def _authenticate(websocket: WebSocket) -> int | None:
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=AUTH_TIMEOUT_SECONDS)
        payload = json.loads(raw)
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("type") != "auth":
        return None
    token = payload.get("token")
    if not isinstance(token, str):
        return None
    try:
        user_id, session_id = decode_token(token)
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return None
    with SessionLocal() as db:
        if not session_is_active(db, user_id, session_id):
            return None
    return user_id


@router.websocket("/ws")
async def realtime_socket(websocket: WebSocket):
    await websocket.accept()
    user_id = await _authenticate(websocket)
    if user_id is None:
        await websocket.close(code=UNAUTHORIZED)
        return
    await websocket.send_json({"type": "ready"})
    await hub.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(user_id, websocket)
