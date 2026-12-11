"""WebSocket connection hub for live NuvamOS events (/ws/events)."""

from typing import Any
from fastapi import WebSocket


class EventHub:
    """Manages active WebSocket clients and broadcasts domain events."""

    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        """Accept and register a WebSocket client."""
        await ws.accept()
        self._connections.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        """Unregister a disconnected WebSocket client."""
        if ws in self._connections:
            self._connections.remove(ws)

    async def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        """Broadcast an event to all connected clients, dropping dead sockets."""
        message = {"type": event_type, "payload": payload}
        stale: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(ws)


event_hub = EventHub()

