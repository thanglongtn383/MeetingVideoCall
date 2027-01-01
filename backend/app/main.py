import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError

from app.config import settings
from app.database import Base, engine, ensure_database
from app.recording_service import run_purge_once
from app.routers import access, admin, auth, calls, friends, meetings, org, recordings, ws

logger = logging.getLogger(__name__)
PURGE_INTERVAL_SECONDS = 3600


async def _purge_loop():
    while True:
        try:
            deleted = await asyncio.to_thread(run_purge_once)
            if deleted:
                logger.info("Đã xóa %s video quá hạn lưu", deleted)
        except Exception:
            logger.exception("Lỗi khi dọn video quá hạn")
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    last_error: Exception | None = None
    for _ in range(30):
        try:
            ensure_database()
            Base.metadata.create_all(bind=engine)
            break
        except OperationalError as exc:
            last_error = exc
            time.sleep(2)
    else:
        raise RuntimeError(f"Không kết nối được database: {last_error}")
    purge_task = asyncio.create_task(_purge_loop())
    yield
    purge_task.cancel()
    engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(org.router)
app.include_router(friends.router)
app.include_router(meetings.router)
app.include_router(access.router)
app.include_router(calls.router)
app.include_router(recordings.router)
app.include_router(admin.router)
app.include_router(ws.router)


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok"}
