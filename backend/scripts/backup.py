"""Sao lưu MeetHub: cơ sở dữ liệu và thư mục video.

Cách chạy (từ thư mục backend):
    python scripts/backup.py --dest <thư mục đích> [--skip-recordings]
"""

import argparse
import json
import os
import shutil
import sqlite3
import sys
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.engine import make_url

from app.config import settings

MANIFEST_NAME = "manifest.json"
DB_DIR = "database"
RECORDINGS_DIR = "recordings"
FORMAT_VERSION = 1
DB_LABELS = {"sqlite": "SQLite", "mssql": "SQL Server"}


def db_kind(database_url: str) -> str:
    backend = make_url(database_url).get_backend_name()
    if backend in DB_LABELS:
        return backend
    raise ValueError(f"Chưa hỗ trợ sao lưu loại cơ sở dữ liệu '{backend}'.")


def sqlite_file(database_url: str) -> Path:
    database = make_url(database_url).database
    if not database or database == ":memory:":
        raise ValueError("Không sao lưu được SQLite trong bộ nhớ (:memory:).")
    return Path(database).expanduser().resolve()


def mssql_database_name(database_url: str) -> str:
    name = make_url(database_url).database
    if not name:
        raise ValueError("DATABASE_URL thiếu tên cơ sở dữ liệu.")
    return name


def quote_ident(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


def quote_literal(value: str) -> str:
    return "N'" + value.replace("'", "''") + "'"


def build_backup_sql(db_name: str, bak_path: Path) -> str:
    return (
        f"BACKUP DATABASE {quote_ident(db_name)} TO DISK = {quote_literal(str(bak_path))} "
        "WITH INIT, CHECKSUM"
    )


def mssql_connect_string(database_url: str) -> str:
    from sqlalchemy.dialects.mssql.pyodbc import MSDialect_pyodbc

    url = make_url(database_url).set(database="master")
    args, _ = MSDialect_pyodbc().create_connect_args(url)
    return args[0]


@contextmanager
def mssql_master_cursor(database_url: str):
    import pyodbc

    conn = pyodbc.connect(mssql_connect_string(database_url), autocommit=True)
    try:
        yield conn.cursor()
    finally:
        conn.close()


def run_statement(cursor, sql: str) -> None:
    cursor.execute(sql)
    while cursor.nextset():
        pass


def backup_sqlite(database_url: str, dest_dir: Path) -> Path:
    source_path = sqlite_file(database_url)
    if not source_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy file SQLite: {source_path}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / source_path.name
    source_uri = source_path.as_uri() + "?mode=ro"
    with closing(sqlite3.connect(source_uri, uri=True)) as source, closing(sqlite3.connect(target)) as dest:
        source.backup(dest)
    with closing(sqlite3.connect(target)) as check:
        result = check.execute("PRAGMA integrity_check").fetchone()[0]
    if result != "ok":
        raise RuntimeError(f"Bản sao SQLite không toàn vẹn: {result}")
    return target


def backup_mssql(database_url: str, bak_path: Path) -> None:
    db_name = mssql_database_name(database_url)
    with mssql_master_cursor(database_url) as cursor:
        run_statement(cursor, build_backup_sql(db_name, bak_path))


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def list_files(root: Path) -> list[dict]:
    entries = []
    for current, _, names in os.walk(root):
        for name in names:
            path = Path(current) / name
            entries.append({"path": path.relative_to(root).as_posix(), "size": path.stat().st_size})
    return sorted(entries, key=lambda entry: entry["path"])


def copy_recordings(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for current, dirs, names in os.walk(source):
        relative = Path(current).relative_to(source)
        for directory in dirs:
            (target / relative / directory).mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copy2(Path(current) / name, target / relative / name)


def run_backup(
    dest_root: Path,
    skip_recordings: bool = False,
    database_url: str | None = None,
    recordings_path: str | None = None,
    now: datetime | None = None,
) -> dict:
    database_url = database_url or settings.database_url
    recordings_src = Path(recordings_path or settings.recordings_path).expanduser().resolve()
    moment = now or datetime.now()
    folder = dest_root.expanduser().resolve() / f"backup-{moment:%Y%m%d-%H%M%S}"
    if folder.exists():
        raise FileExistsError(f"Thư mục sao lưu đã tồn tại: {folder}")
    folder.mkdir(parents=True)

    kind = db_kind(database_url)
    db_dir = folder / DB_DIR
    if kind == "sqlite":
        db_name = sqlite_file(database_url).name
        db_path = backup_sqlite(database_url, db_dir)
    else:
        db_name = mssql_database_name(database_url)
        db_path = db_dir / f"{db_name}.bak"
        db_dir.mkdir()
        backup_mssql(database_url, db_path)
        if not db_path.is_file():
            raise FileNotFoundError(
                f"Không thấy file .bak tại {db_path}. Đường dẫn đích phải nằm trên máy SQL Server "
                "và tài khoản dịch vụ SQL phải có quyền ghi vào thư mục đó."
            )

    warnings = []
    if not skip_recordings:
        if recordings_src.is_dir():
            copy_recordings(recordings_src, folder / RECORDINGS_DIR)
        else:
            warnings.append(f"Không tìm thấy thư mục video {recordings_src}; bản sao lưu không có video.")

    files = list_files(folder)
    db_entries = [entry for entry in files if entry["path"].startswith(f"{DB_DIR}/")]
    recording_entries = [entry for entry in files if entry["path"].startswith(f"{RECORDINGS_DIR}/")]
    manifest = {
        "format_version": FORMAT_VERSION,
        "created_at": moment.astimezone().isoformat(timespec="seconds"),
        "db_type": kind,
        "db_name": db_name,
        "db_file": f"{DB_DIR}/{db_path.name}",
        "skip_recordings": skip_recordings,
        "recording_count": len(recording_entries),
        "recording_bytes": sum(entry["size"] for entry in recording_entries),
        "total_bytes": sum(entry["size"] for entry in files),
        "files": files,
    }
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "folder": folder,
        "db_type": kind,
        "db_name": db_name,
        "db_bytes": sum(entry["size"] for entry in db_entries),
        "recording_count": len(recording_entries),
        "recording_bytes": manifest["recording_bytes"],
        "skip_recordings": skip_recordings,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sao lưu cơ sở dữ liệu và video MeetHub.")
    parser.add_argument("--dest", required=True, help="Thư mục đích; script tạo thư mục con backup-<thời gian>.")
    parser.add_argument("--skip-recordings", action="store_true", help="Không sao lưu thư mục video.")
    args = parser.parse_args(argv)

    dest = Path(args.dest).expanduser()
    if not dest.is_absolute():
        print(
            f"CẢNH BÁO: đường dẫn đích '{args.dest}' không phải đường dẫn tuyệt đối. "
            "Với SQL Server, đường dẫn phải hợp lệ trên máy SQL Server."
        )

    try:
        result = run_backup(dest, skip_recordings=args.skip_recordings)
    except Exception as exc:
        print(f"LỖI: sao lưu thất bại: {exc}", file=sys.stderr)
        return 1

    for warning in result["warnings"]:
        print(f"CẢNH BÁO: {warning}")
    print(f"Sao lưu hoàn tất: {result['folder']}")
    print(f"Cơ sở dữ liệu: {DB_LABELS[result['db_type']]} ({result['db_name']}), {human_size(result['db_bytes'])}")
    if result["skip_recordings"]:
        print("Video: bỏ qua (--skip-recordings)")
    else:
        print(f"Video: {result['recording_count']} file, {human_size(result['recording_bytes'])}")
    print(f"Manifest: {result['folder'] / MANIFEST_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
