import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError

from app.config import settings
from app.database import Base, engine, ensure_database
from app.routers import access, admin, auth, calls, friends, meetings, org, recordings, ws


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
    yield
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
