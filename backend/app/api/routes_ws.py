"""
WebSocket endpoint for the live dashboard.

AUTH ON WEBSOCKETS — the gotcha:
  Browsers can't set custom headers (like Authorization) on the WS handshake, so
  the usual Bearer-header dependency doesn't apply. The standard workaround is to
  pass the access token as a query param: ws://host/ws/dashboard?token=<jwt>.
  We validate it manually and close with code 1008 (policy violation) if invalid.

CONNECT FLOW:
  validate token -> accept -> send snapshot of all live agents -> then just relay
  pub/sub updates (pushed by the redis_subscriber task) until the client leaves.
  We loop on receive() only to detect disconnects; the dashboard is read-only.
"""
import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.core.security import decode_token
from app.services.ws_manager import current_snapshot, manager

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/dashboard")
async def ws_dashboard(websocket: WebSocket, token: str | None = None):
    # ── authenticate BEFORE accepting ──
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    try:
        claims = decode_token(token)
        if claims.get("type") != "access":
            raise jwt.PyJWTError()
    except jwt.PyJWTError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # ── join the broadcast set ──
    await manager.connect(websocket)
    try:
        # Initial state so the map isn't empty until the next ping arrives.
        await websocket.send_text(await current_snapshot())
        # Keep the socket open. We don't expect inbound messages; receive() simply
        # blocks until the client disconnects (raising WebSocketDisconnect).
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)
