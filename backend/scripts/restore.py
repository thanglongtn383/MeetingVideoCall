"""Khôi phục MeetHub từ bản sao lưu do scripts/backup.py tạo.

Cách chạy (từ thư mục backend):
    python scripts/restore.py --from <thư mục backup> [--recordings-to <thư mục>] [--yes]
"""

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from scripts.backup import (
    DB_LABELS,
    MANIFEST_NAME,
    RECORDINGS_DIR,
    db_kind,
    human_size,
    list_files,
    mssql_database_name,
    mssql_master_cursor,
    quote_ident,
    quote_literal,
    run_statement,
    sqlite_file,
)


def load_manifest(backup_dir: Path) -> dict:
    path = backup_dir / MANIFEST_NAME
    if not path.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy {MANIFEST_NAME} trong {backup_dir}; bản sao lưu có thể chưa hoàn tất."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def verify_backup(backup_dir: Path, manifest: dict) -> list[dict]:
    root = backup_dir.resolve()
    problems = []
    for entry in manifest["files"]:
        path = (root / entry["path"]).resolve()
        if root not in path.parents:
            problems.append(f"đường dẫn không hợp lệ: {entry['path']}")
        elif not path.is_file():
            problems.append(f"thiếu file: {entry['path']}")
        elif path.stat().st_size != entry["size"]:
            problems.append(f"sai dung lượng: {entry['path']}")
    if problems:
        shown = "; ".join(problems[:10])
        more = f" (và {len(problems) - 10} lỗi khác)" if len(problems) > 10 else ""
        raise ValueError(f"Bản sao lưu không đầy đủ: {shown}{more}")
    return manifest["files"]


def restore_sqlite(database_url: str, backup_file: Path, stamp: str | None = None) -> list[Path]:
    target = sqlite_file(database_url)
    if not backup_file.is_file():
        raise FileNotFoundError(f"Không tìm thấy file sao lưu: {backup_file}")
    stamp = stamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_name(f"{target.name}.khoi-phuc-{stamp}.tmp")
    try:
        shutil.copy2(backup_file, staging)
    except Exception:
        staging.unlink(missing_ok=True)
        raise
    moved = []
    for suffix in ("", "-wal", "-shm", "-journal"):
        current = target.with_name(target.name + suffix)
        if current.exists():
            aside = current.with_name(f"{current.name}.truoc-khoi-phuc-{stamp}")
            current.rename(aside)
            moved.append(aside)
    staging.replace(target)
    return moved


def restore_mssql(database_url: str, bak_file: Path) -> None:
    db_name = mssql_database_name(database_url)
    ident = quote_ident(db_name)
    bak = quote_literal(str(bak_file))
    db_exists = f"DB_ID({quote_literal(db_name)}) IS NOT NULL"
    with mssql_master_cursor(database_url) as cursor:
        run_statement(cursor, f"RESTORE VERIFYONLY FROM DISK = {bak} WITH CHECKSUM")
        run_statement(cursor, f"IF {db_exists} ALTER DATABASE {ident} SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
        try:
            run_statement(cursor, f"RESTORE DATABASE {ident} FROM DISK = {bak} WITH REPLACE, CHECKSUM, RECOVERY")
        finally:
            run_statement(cursor, f"IF {db_exists} ALTER DATABASE {ident} SET MULTI_USER")


def restore_recordings(source: Path, target: Path) -> int:
    count = 0
    for entry in list_files(source):
        destination = target / entry["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / entry["path"], destination)
        count += 1
    return count


def run_restore(
    backup_dir: Path,
    database_url: str | None = None,
    recordings_to: Path | None = None,
    assume_yes: bool = False,
    confirm=input,
) -> bool:
    database_url = database_url or settings.database_url
    manifest = load_manifest(backup_dir)
    files = verify_backup(backup_dir, manifest)
    paths = {entry["path"] for entry in files}
    if manifest["db_file"] not in paths:
        raise ValueError(f"Manifest không liệt kê file cơ sở dữ liệu {manifest['db_file']}.")

    kind = db_kind(database_url)
    if manifest["db_type"] != kind:
        raise ValueError(
            f"Bản sao lưu là {DB_LABELS.get(manifest['db_type'], manifest['db_type'])} "
            f"nhưng cấu hình hiện tại là {DB_LABELS[kind]}."
        )

    root = backup_dir.resolve()
    db_file = root / manifest["db_file"]
    recording_entries = [entry for entry in files if entry["path"].startswith(f"{RECORDINGS_DIR}/")]
    target_recordings = None
    if recording_entries:
        target_recordings = Path(recordings_to or settings.recordings_path).expanduser().resolve()
    target_db = sqlite_file(database_url) if kind == "sqlite" else mssql_database_name(database_url)

    print(f"Bản sao lưu: {root}")
    print(f"Sẽ ghi đè cơ sở dữ liệu {DB_LABELS[kind]}: {target_db}")
    if target_recordings is not None:
        recording_bytes = sum(entry["size"] for entry in recording_entries)
        print(
            f"Sẽ chép {len(recording_entries)} file video ({human_size(recording_bytes)}) "
            f"vào: {target_recordings}. File trùng tên sẽ bị ghi đè."
        )
    else:
        print("Bản sao lưu không có video để khôi phục.")
    print("Hãy dừng ứng dụng MeetHub trước khi khôi phục. Script không xóa dữ liệu; file DB cũ được đổi tên để giữ lại.")

    if not assume_yes:
        answer = confirm("Gõ 'yes' để xác nhận khôi phục: ").strip().lower()
        if answer != "yes":
            print("Đã hủy; không có gì bị thay đổi.")
            return False

    if kind == "sqlite":
        for moved in restore_sqlite(database_url, db_file):
            print(f"Đã đổi tên file cũ thành: {moved}")
    else:
        restore_mssql(database_url, db_file)
    print("Đã khôi phục cơ sở dữ liệu.")

    if target_recordings is not None:
        copied = restore_recordings(root / RECORDINGS_DIR, target_recordings)
        print(f"Đã chép {copied} file video vào: {target_recordings}")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Khôi phục cơ sở dữ liệu và video MeetHub từ bản sao lưu.")
    parser.add_argument("--from", dest="source", required=True, help="Thư mục backup-<thời gian> chứa manifest.json.")
    parser.add_argument("--recordings-to", help="Thư mục đích để chép video; mặc định là RECORDINGS_PATH.")
    parser.add_argument("--yes", action="store_true", help="Không hỏi xác nhận, ghi đè ngay.")
    args = parser.parse_args(argv)

    source = Path(args.source).expanduser()
    if not source.is_absolute():
        print(
            f"CẢNH BÁO: đường dẫn nguồn '{args.source}' không phải đường dẫn tuyệt đối. "
            "Với SQL Server, file .bak phải nằm ở đường dẫn hợp lệ trên máy SQL Server."
        )
    recordings_to = Path(args.recordings_to).expanduser() if args.recordings_to else None

    try:
        done = run_restore(source, recordings_to=recordings_to, assume_yes=args.yes)
    except Exception as exc:
        print(f"LỖI: khôi phục thất bại: {exc}", file=sys.stderr)
        return 1
    if not done:
        return 1
    print("Khôi phục hoàn tất. Có thể khởi động lại ứng dụng MeetHub.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
