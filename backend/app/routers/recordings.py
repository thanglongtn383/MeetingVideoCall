import os
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.livekit_service import user_is_connected
from app.models import Meeting, Recording, User
from app.recording_service import file_path
from app.routers.meetings import can_access, get_meeting_or_404
from app.schemas import (
    RecordingChunkOut,
    RecordingOut,
    RecordingStartOut,
    RecordingStopIn,
    ScreenRecordingIn,
)
from app.serializers import recording_out
from app.settings_service import get_settings

router = APIRouter(prefix="/api", tags=["recordings"])

RECORDING_OPTIONS = (joinedload(Recording.meeting), joinedload(Recording.starter))
MEETING_KIND = "meeting"
SCREEN_KIND = "screen"


def _load(db: Session, recording_id: int) -> Recording:
    recording = db.scalar(select(Recording).options(*RECORDING_OPTIONS).where(Recording.id == recording_id))
    if recording is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy bản ghi")
    return recording


def _ensure_enabled(db: Session) -> None:
    if not get_settings(db)["recording_enabled"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Quản trị viên đã tắt tính năng ghi hình")


def _create(db: Session, recording: Recording) -> Recording:
    db.add(recording)
    db.commit()
    db.refresh(recording)
    file_path(recording).touch()
    return recording


@router.post("/meetings/{code}/recordings", response_model=RecordingStartOut, status_code=status.HTTP_201_CREATED)
async def start_recording(
    code: str,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không có quyền ghi hình cuộc họp này")
    _ensure_enabled(db)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    running_rows = db.execute(
        select(Recording, Meeting)
        .join(Meeting, Meeting.id == Recording.meeting_id)
        .where(
            Recording.started_by == me.id,
            Recording.kind == MEETING_KIND,
            Recording.status == "recording",
        )
    ).all()
    cache: dict = {}
    for row, other in running_rows:
        if other.is_active and await user_is_connected(other.code, me.id, cache):
            if other.id == meeting.id:
                raise HTTPException(status.HTTP_409_CONFLICT, "Bạn đang ghi hình cuộc họp này trên thiết bị khác")
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Bạn đang ghi hình một cuộc họp khác trên thiết bị khác. Hãy dừng ghi hình đó trước.",
            )
        row.status = "interrupted"
    db.commit()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    recording = _create(
        db,
        Recording(
            kind=MEETING_KIND,
            meeting_id=meeting.id,
            title=meeting.title,
            file_name=f"{meeting.code}-{stamp}-u{me.id}-{secrets.token_hex(3)}.webm",
            status="recording",
            started_by=me.id,
        ),
    )
    return RecordingStartOut(id=recording.id, status=recording.status)


@router.post("/screen-recordings", response_model=RecordingStartOut, status_code=status.HTTP_201_CREATED)
def start_screen_recording(
    payload: ScreenRecordingIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_enabled(db)
    now = datetime.now(timezone.utc)
    stale = db.scalars(
        select(Recording).where(
            Recording.kind == SCREEN_KIND,
            Recording.started_by == me.id,
            Recording.status == "recording",
        )
    ).all()
    for item in stale:
        item.status = "interrupted"
        item.ended_at = now

    recording = _create(
        db,
        Recording(
            kind=SCREEN_KIND,
            meeting_id=None,
            title=payload.title.strip() or "Quay màn hình",
            file_name=f"screen-{me.id}-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}.webm",
            status="recording",
            started_by=me.id,
        ),
    )
    return RecordingStartOut(id=recording.id, status=recording.status)


@router.post("/recordings/{recording_id}/chunks", response_model=RecordingChunkOut)
async def upload_chunk(
    recording_id: int,
    request: Request,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recording = _load(db, recording_id)
    if recording.started_by != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người bắt đầu ghi hình mới được tải dữ liệu")
    if recording.status != "recording":
        raise HTTPException(status.HTTP_409_CONFLICT, "Bản ghi đã kết thúc")

    written = 0
    with open(file_path(recording), "ab") as target:
        async for chunk in request.stream():
            target.write(chunk)
            written += len(chunk)
    recording.size_bytes = (recording.size_bytes or 0) + written
    db.commit()
    return RecordingChunkOut(size_bytes=recording.size_bytes)


@router.post("/recordings/{recording_id}/stop", response_model=RecordingOut)
def stop_recording(
    recording_id: int,
    payload: RecordingStopIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recording = _load(db, recording_id)
    if recording.started_by != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người bắt đầu ghi hình mới được dừng")
    if recording.status == "recording":
        recording.status = "finished"
        recording.ended_at = datetime.now(timezone.utc)
        recording.duration_seconds = payload.duration_seconds
        db.commit()
        db.refresh(recording)
    return recording_out(recording)


@router.get("/recordings", response_model=list[RecordingOut])
def list_recordings(me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Recording)
        .options(*RECORDING_OPTIONS)
        .where(Recording.started_by == me.id)
        .order_by(Recording.started_at.desc())
        .limit(300)
    ).all()
    return [recording_out(r) for r in rows]


@router.get("/recordings/{recording_id}/file")
def download_recording(recording_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recording = _load(db, recording_id)
    if recording.started_by != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người quay mới được xem hoặc tải video này")
    path = file_path(recording)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File ghi hình không còn trên máy chủ")
    return FileResponse(path, media_type="video/webm", filename=f"{recording.title}.webm")


@router.delete("/recordings/{recording_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recording(recording_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recording = _load(db, recording_id)
    if recording.started_by != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người quay mới được xóa video này")
    if recording.status == "recording":
        raise HTTPException(status.HTTP_409_CONFLICT, "Hãy dừng ghi hình trước khi xóa")
    path = file_path(recording)
    if path.exists():
        os.remove(path)
    db.delete(recording)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
