import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

KEEPALIVE_SECONDS = 15


class Broadcaster:
    """Простой in-memory pub/sub для SSE (один процесс приложения)."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)

    async def publish(self, event: dict) -> None:
        for queue in self._subscribers:
            await queue.put(event)


broadcaster = Broadcaster()

router = APIRouter(tags=["events"])


@router.get("/events", summary="SSE-поток событий (obligation_deleted)")
async def events(request: Request) -> StreamingResponse:
    queue = broadcaster.subscribe()

    async def stream():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=KEEPALIVE_SECONDS)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            broadcaster.unsubscribe(queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
