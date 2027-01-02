from datetime import datetime, timezone
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user
from app.minutes_export import build_minutes_docx
from app.models import Meeting, MeetingMinutes, MeetingNote, MinuteAction, User
from app.routers.meetings import can_access, get_meeting_or_404, require_host
from app.schemas import MeetingNoteIn, MeetingNoteOut, MinutesIn, MinutesOut

router = APIRouter(prefix="/api/meetings", tags=["notes"])


def _note_out(note: MeetingNote) -> MeetingNoteOut:
    created = note.created_at if note.created_at.tzinfo else note.created_at.replace(tzinfo=timezone.utc)
    return MeetingNoteOut(
        id=note.id,
        author_id=note.author_id,
        author_name=note.author.display_name,
        text=note.text,
        created_at=created,
    )


def _require_access(db: Session, meeting: Meeting, me: User) -> None:
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không có quyền xem cuộc họp này")


def _load_minutes(db: Session, meeting_id: int) -> MeetingMinutes | None:
    return db.scalar(
        select(MeetingMinutes)
        .options(selectinload(MeetingMinutes.actions))
        .where(MeetingMinutes.meeting_id == meeting_id)
    )


def _minutes_out(db: Session, meeting: Meeting, minutes: MeetingMinutes | None, me: User) -> MinutesOut:
    updater_name = None
    updated_at = None
    if minutes is not None:
        updated_at = minutes.updated_at if minutes.updated_at.tzinfo else minutes.updated_at.replace(tzinfo=timezone.utc)
        if minutes.updated_by_id is not None:
            updater = db.get(User, minutes.updated_by_id)
            updater_name = updater.display_name if updater else None
    return MinutesOut(
        summary=minutes.summary if minutes else "",
        discussion=minutes.discussion if minutes else "",
        decisions=minutes.decisions if minutes else "",
        actions=[
            {"id": a.id, "task": a.task, "owner": a.owner, "due_date": a.due_date, "done": a.done}
            for a in (minutes.actions if minutes else [])
        ],
        meeting_code=meeting.code,
        meeting_title=meeting.title,
        updated_by_name=updater_name,
        updated_at=updated_at,
        can_edit=meeting.host_id == me.id,
    )


@router.get("/{code}/notes", response_model=list[MeetingNoteOut])
def list_notes(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    _require_access(db, meeting, me)
    notes = db.scalars(
        select(MeetingNote)
        .options(selectinload(MeetingNote.author))
        .where(MeetingNote.meeting_id == meeting.id, MeetingNote.author_id == me.id)
        .order_by(MeetingNote.created_at, MeetingNote.id)
    ).all()
    return [_note_out(note) for note in notes]


@router.post("/{code}/notes", response_model=MeetingNoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    code: str,
    payload: MeetingNoteIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    _require_access(db, meeting, me)
    note = MeetingNote(meeting_id=meeting.id, author_id=me.id, text=payload.text.strip())
    db.add(note)
    db.commit()
    db.refresh(note)
    return _note_out(note)


@router.delete("/{code}/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(code: str, note_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    note = db.scalar(
        select(MeetingNote).where(
            MeetingNote.id == note_id,
            MeetingNote.meeting_id == meeting.id,
            MeetingNote.author_id == me.id,
        )
    )
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy ghi chú")
    db.delete(note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{code}/minutes", response_model=MinutesOut)
def get_minutes(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    _require_access(db, meeting, me)
    return _minutes_out(db, meeting, _load_minutes(db, meeting.id), me)


@router.put("/{code}/minutes", response_model=MinutesOut)
def save_minutes(
    code: str,
    payload: MinutesIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    minutes = _load_minutes(db, meeting.id)
    if minutes is None:
        minutes = MeetingMinutes(meeting_id=meeting.id)
        db.add(minutes)
    minutes.summary = payload.summary.strip()
    minutes.discussion = payload.discussion.strip()
    minutes.decisions = payload.decisions.strip()
    minutes.updated_by_id = me.id
    minutes.updated_at = datetime.now(timezone.utc)
    minutes.actions = [
        MinuteAction(
            position=index,
            task=action.task.strip(),
            owner=action.owner.strip(),
            due_date=action.due_date.strip(),
            done=action.done,
        )
        for index, action in enumerate(payload.actions)
    ]
    db.commit()
    minutes = _load_minutes(db, meeting.id)
    return _minutes_out(db, meeting, minutes, me)


@router.get("/{code}/minutes/export")
def export_minutes(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = db.scalar(
        select(Meeting)
        .options(selectinload(Meeting.host), selectinload(Meeting.invites))
        .where(Meeting.code == code.strip())
    )
    if meeting is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy cuộc họp với mã này")
    _require_access(db, meeting, me)
    minutes = _load_minutes(db, meeting.id)
    content = build_minutes_docx(meeting, minutes)
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="bien-ban-{meeting.code}.docx"'},
    )
