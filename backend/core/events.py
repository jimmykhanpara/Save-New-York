"""Thread-safe Server-Sent Events (SSE) broadcaster with RBAC-aware channels."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any


@dataclass
class _ClientSub:
    queue: asyncio.Queue[str]
    is_staff: bool


class SSEBroadcaster:
    """Broadcasts live incident and personnel events across async and threadpool contexts."""

    def __init__(self) -> None:
        self._subs: list[_ClientSub] = []
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, is_staff: bool = False) -> asyncio.Queue[str]:
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            pass
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
        self._subs.append(_ClientSub(queue=q, is_staff=is_staff))
        return q

    def unsubscribe(self, q: asyncio.Queue[str]) -> None:
        self._subs = [s for s in self._subs if s.queue is not q]

    def _enqueue(self, event: str, staff_payload: dict[str, Any], public_payload: dict[str, Any]) -> None:
        staff_msg = f"event: {event}\ndata: {json.dumps(staff_payload)}\n\n"
        public_msg = f"event: {event}\ndata: {json.dumps(public_payload)}\n\n"
        dead: list[asyncio.Queue[str]] = []
        for sub in list(self._subs):
            msg = staff_msg if sub.is_staff else public_msg
            try:
                sub.queue.put_nowait(msg)
            except asyncio.QueueFull:
                dead.append(sub.queue)
        if dead:
            self._subs = [s for s in self._subs if s.queue not in dead]

    def publish(self, event: str, data: dict[str, Any], public_data: dict[str, Any] | None = None) -> None:
        """Thread-safe publish callable from sync FastAPI threadpool handlers or async routes."""
        pub = public_data if public_data is not None else {"type": event}
        loop = self._loop
        if loop and loop.is_running():
            try:
                running = asyncio.get_running_loop()
            except RuntimeError:
                running = None
            if running is loop:
                self._enqueue(event, data, pub)
            else:
                loop.call_soon_threadsafe(self._enqueue, event, data, pub)
        else:
            self._enqueue(event, data, pub)


BROADCASTER = SSEBroadcaster()
