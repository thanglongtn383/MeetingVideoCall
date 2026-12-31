import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.realtime import hub
from app.security import decode_token

router = APIRouter(tags=["realtime"])


@router.websocket("/ws")
async def realtime_socket(websocket: WebSocket, token: str = Query(...)):
    try:
        user_id = decode_token(token)
    except jwt.PyJWTError:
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
