import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.database import SessionLocal
from app.realtime import hub
from app.security import decode_token
from app.session_service import session_is_active

router = APIRouter(tags=["realtime"])


@router.websocket("/ws")
async def realtime_socket(websocket: WebSocket, token: str = Query(...)):
    try:
        user_id, session_id = decode_token(token)
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        await websocket.close(code=4401)
        return
    with SessionLocal() as db:
        allowed = session_is_active(db, user_id, session_id)
    if not allowed:
        await websocket.close(code=4401)
        return
    await hub.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(user_id, websocket)
