"""Real-time Server-Sent Events (SSE) stream endpoint."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from backend.core.events import BROADCASTER
from backend.core.security import get_optional_user
from backend.models import User

router = APIRouter(prefix="/api", tags=["Real-Time Events"])


@router.get("/events")
async def sse_events(user: User | None = Depends(get_optional_user)):
    is_staff = user is not None and user.role in ("coordinator", "reporter", "responder")

    async def generator():
        q = BROADCASTER.subscribe(is_staff=is_staff)
        try:
            yield f'event: connected\ndata: {{"status": "live", "scope": "{"staff" if is_staff else "public"}"}}\n\n'
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            BROADCASTER.unsubscribe(q)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
