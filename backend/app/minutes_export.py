from io import BytesIO
from zoneinfo import ZoneInfo

from docx import Document
from docx.shared import Pt

from app.models import Meeting, MeetingMinutes

APP_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _paragraphs(document, text: str) -> None:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        document.add_paragraph("(Không có)")
        return
    for line in lines:
        document.add_paragraph(line)


def build_minutes_docx(meeting: Meeting, minutes: MeetingMinutes | None) -> bytes:
    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    document.add_heading("BIÊN BẢN CUỘC HỌP", level=1)
    document.add_paragraph(f"Tiêu đề: {meeting.title}")
    document.add_paragraph(f"Mã cuộc họp: {meeting.code}")
    document.add_paragraph(f"Người chủ trì: {meeting.host.display_name}")
    when = meeting.scheduled_start or meeting.started_at or meeting.created_at
    if when is not None:
        if when.tzinfo is None:
            when = when.replace(tzinfo=APP_TZ)
        document.add_paragraph(f"Thời gian: {when.astimezone(APP_TZ):%d/%m/%Y %H:%M}")

    invitees = [invite.user.display_name for invite in meeting.invites if invite.user is not None]
    document.add_heading("Thành phần tham dự (mời)", level=2)
    if invitees:
        for name in invitees:
            document.add_paragraph(name, style="List Bullet")
    else:
        document.add_paragraph("(Không có)")

    document.add_heading("Tóm tắt", level=2)
    _paragraphs(document, minutes.summary if minutes else "")

    document.add_heading("Nội dung thảo luận", level=2)
    _paragraphs(document, minutes.discussion if minutes else "")

    document.add_heading("Kết luận / quyết định", level=2)
    _paragraphs(document, minutes.decisions if minutes else "")

    document.add_heading("Công việc cần thực hiện", level=2)
    actions = minutes.actions if minutes else []
    if actions:
        table = document.add_table(rows=1, cols=5)
        table.style = "Table Grid"
        headers = ["STT", "Công việc", "Người phụ trách", "Hạn", "Hoàn thành"]
        for cell, header in zip(table.rows[0].cells, headers):
            cell.text = header
        for index, action in enumerate(actions, start=1):
            row = table.add_row().cells
            row[0].text = str(index)
            row[1].text = action.task
            row[2].text = action.owner or ""
            row[3].text = action.due_date or ""
            row[4].text = "Có" if action.done else "Chưa"
    else:
        document.add_paragraph("(Không có)")

    updated = minutes.updated_at if minutes else None
    if updated is not None:
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=APP_TZ)
        document.add_paragraph("")
        document.add_paragraph(f"Cập nhật lần cuối: {updated.astimezone(APP_TZ):%d/%m/%Y %H:%M}")

    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
