import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import Meeting, MeetingInvite, Recording, User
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


def _storage_dir() -> Path:
    path = Path(settings.recordings_path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _file_path(recording: Recording) -> Path:
    return _storage_dir() / recording.file_name


def _load(db: Session, recording_id: int) -> Recording:
    recording = db.scalar(select(Recording).options(*RECORDING_OPTIONS).where(Recording.id == recording_id))
    if recording is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy bản ghi")
    return recording


def _can_view(db: Session, recording: Recording, user: User) -> bool:
    if recording.kind == SCREEN_KIND:
        return recording.started_by == user.id
    if user.is_admin or recording.started_by == user.id or recording.meeting.host_id == user.id:
        return True
    return can_access(db, recording.meeting, user)


def _can_delete(recording: Recording, user: User) -> bool:
    if recording.kind == SCREEN_KIND:
        return recording.started_by == user.id
    return user.is_admin or recording.started_by == user.id or recording.meeting.host_id == user.id


@router.post("/meetings/{code}/recordings", response_model=RecordingStartOut, status_code=status.HTTP_201_CREATED)
def start_recording(
    code: str,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    if meeting.host_id != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người tổ chức mới được ghi hình")
    if not get_settings(db)["recording_enabled"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Quản trị viên đã tắt tính năng ghi hình")
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    running = db.scalar(
        select(Recording.id).where(Recording.meeting_id == meeting.id, Recording.status == "recording")
    )
    if running is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cuộc họp đang được ghi hình")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    file_name = f"{meeting.code}-{stamp}-{secrets.token_hex(3)}.webm"
    recording = Recording(
        kind=MEETING_KIND,
        meeting_id=meeting.id,
        title=meeting.title,
        file_name=file_name,
        status="recording",
        started_by=me.id,
    )
    db.add(recording)
    db.commit()
    db.refresh(recording)
    _file_path(recording).touch()
    return RecordingStartOut(id=recording.id, status=recording.status)


@router.post("/screen-recordings", response_model=RecordingStartOut, status_code=status.HTTP_201_CREATED)
def start_screen_recording(
    payload: ScreenRecordingIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not get_settings(db)["recording_enabled"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Quản trị viên đã tắt tính năng ghi hình")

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

    title = payload.title.strip() or "Quay màn hình"
    file_name = f"screen-{me.id}-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}.webm"
    recording = Recording(
        kind=SCREEN_KIND,
        meeting_id=None,
        title=title,
        file_name=file_name,
        status="recording",
        started_by=me.id,
    )
    db.add(recording)
    db.commit()
    db.refresh(recording)
    _file_path(recording).touch()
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
    with open(_file_path(recording), "ab") as target:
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
    own_screen = and_(Recording.kind == SCREEN_KIND, Recording.started_by == me.id)
    if me.is_admin:
        visible = or_(own_screen, Recording.kind == MEETING_KIND)
    else:
        invited = select(MeetingInvite.meeting_id).where(MeetingInvite.user_id == me.id)
        meeting_visible = and_(
            Recording.kind == MEETING_KIND,
            or_(
                Recording.started_by == me.id,
                Meeting.host_id == me.id,
                Recording.meeting_id.in_(invited),
            ),
        )
        visible = or_(own_screen, meeting_visible)
    query = (
        select(Recording)
        .options(*RECORDING_OPTIONS)
        .outerjoin(Meeting, Meeting.id == Recording.meeting_id)
        .where(visible)
    )
    rows = db.scalars(query.order_by(Recording.started_at.desc()).limit(300)).all()
    return [recording_out(r) for r in rows]


@router.get("/recordings/{recording_id}/file")
def download_recording(recording_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recording = _load(db, recording_id)
    if not _can_view(db, recording, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không có quyền xem bản ghi này")
    path = _file_path(recording)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File ghi hình không còn trên máy chủ")
    return FileResponse(path, media_type="video/webm", filename=f"{recording.title}.webm")


@router.delete("/recordings/{recording_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recording(recording_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recording = _load(db, recording_id)
    if not _can_delete(recording, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không có quyền xóa bản ghi này")
    if recording.status == "recording":
        raise HTTPException(status.HTTP_409_CONFLICT, "Hãy dừng ghi hình trước khi xóa")
    path = _file_path(recording)
    if path.exists():
        os.remove(path)
    db.delete(recording)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
