from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.routers.obligations import router as obligations_router
from app.sse import router as sse_router

app = FastAPI(
    title="Умный реестр подписок",
)

app.include_router(obligations_router)
app.include_router(sse_router)


@app.get("/health", tags=["service"])
async def health() -> dict:
    return {"status": "ok"}
