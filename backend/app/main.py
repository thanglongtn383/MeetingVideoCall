import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError

from app.config import enforce_secrets, settings
from app.database import Base, engine, ensure_database
from app.realtime import hub
from app.recording_service import run_purge_once
from app.routers import access, admin, auth, calls, friends, meetings, notes, org, recordings, series, ws
from app.series_service import run_generation_once, run_reminders_once

logger = logging.getLogger(__name__)
PURGE_INTERVAL_SECONDS = 3600
REMINDER_INTERVAL_SECONDS = 30
GENERATION_INTERVAL_SECONDS = 3600


async def _purge_loop():
    while True:
        try:
            deleted = await asyncio.to_thread(run_purge_once)
            if deleted:
                logger.info("Đã xóa %s video quá hạn lưu", deleted)
        except Exception:
            logger.exception("Lỗi khi dọn video quá hạn")
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)


async def _schedule_loop():
    last_generation = 0.0
    while True:
        try:
            if time.monotonic() - last_generation >= GENERATION_INTERVAL_SECONDS:
                await asyncio.to_thread(run_generation_once)
                last_generation = time.monotonic()
            deliveries = await asyncio.to_thread(run_reminders_once)
            for user_ids, payload in deliveries:
                for uid in user_ids:
                    await hub.send_to_user(uid, payload)
        except Exception:
            logger.exception("Lỗi khi xử lý lịch định kỳ hoặc nhắc lịch")
        await asyncio.sleep(REMINDER_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    for problem in enforce_secrets(settings):
        logger.warning("Cảnh báo bảo mật: %s", problem)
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
    schedule_task = asyncio.create_task(_schedule_loop())
    yield
    purge_task.cancel()
    schedule_task.cancel()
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
app.include_router(notes.router)
app.include_router(series.router)
app.include_router(access.router)
app.include_router(calls.router)
app.include_router(recordings.router)
app.include_router(admin.router)
app.include_router(ws.router)


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok"}
