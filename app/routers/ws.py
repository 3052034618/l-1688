from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query

from app.services.seat_lock import add_connection, remove_connection
from app.utils.auth import decode_token

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/notifications")
async def ws_notifications(websocket: WebSocket, token: str = Query(...)):
    await websocket.accept()
    try:
        payload = decode_token(token)
        user_id = int(payload.get("sub", 0))
        if not user_id:
            await websocket.close(code=4001)
            return
        add_connection(user_id, websocket)
        while True:
            try:
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
            except WebSocketDisconnect:
                break
    except Exception:
        pass
    finally:
        remove_connection(user_id, websocket)
