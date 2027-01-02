import json
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from scripts.backup import run_backup
from scripts.restore import restore_sqlite, run_restore


@pytest.fixture(autouse=True)
def fresh_database():
    yield


@pytest.fixture(scope="session", autouse=True)
def _remove_test_database_file():
    yield


MOMENT = datetime(2027, 1, 1, 20, 0, 0)
FOLDER_NAME = "backup-20270101-200000"


def sqlite_url(db_file: Path) -> str:
    return f"sqlite:///{db_file.as_posix()}"


def write_notes(url: str, bodies: list[str]) -> None:
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)"))
            conn.execute(text("DELETE FROM notes"))
            for body in bodies:
                conn.execute(text("INSERT INTO notes (body) VALUES (:body)"), {"body": body})
    finally:
        engine.dispose()


def read_notes(url: str) -> list[str]:
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return [row[0] for row in conn.execute(text("SELECT body FROM notes ORDER BY id"))]
    finally:
        engine.dispose()


@pytest.fixture
def workspace(tmp_path):
    db_dir = tmp_path / "data"
    db_dir.mkdir()
    db_file = db_dir / "meeting.db"
    url = sqlite_url(db_file)
    write_notes(url, ["ban dau 1", "ban dau 2"])
    recordings = tmp_path / "recordings"
    (recordings / "phong-a").mkdir(parents=True)
    (recordings / "phong-a" / "buoi1.webm").write_bytes(b"video-1" * 100)
    (recordings / "buoi2.webm").write_bytes(b"video-2" * 50)
    return {
        "db_file": db_file,
        "url": url,
        "recordings": recordings,
        "dest": tmp_path / "backups",
        "root": tmp_path,
    }


def do_backup(ws: dict, skip_recordings: bool = False) -> Path:
    result = run_backup(
        ws["dest"],
        skip_recordings=skip_recordings,
        database_url=ws["url"],
        recordings_path=str(ws["recordings"]),
        now=MOMENT,
    )
    return result["folder"]


def load_manifest(folder: Path) -> dict:
    return json.loads((folder / "manifest.json").read_text(encoding="utf-8"))


def test_sao_luu_tao_thu_muc_co_dau_thoi_gian_va_manifest(workspace):
    folder = do_backup(workspace)

    assert folder == (workspace["dest"] / FOLDER_NAME).resolve()
    manifest = load_manifest(folder)
    assert manifest["db_type"] == "sqlite"
    assert manifest["db_name"] == "meeting.db"
    assert manifest["db_file"] == "database/meeting.db"
    assert manifest["skip_recordings"] is False
    assert manifest["recording_count"] == 2
    assert manifest["recording_bytes"] == 700 + 350
    assert manifest["created_at"].startswith("2027-01-01T20:00:00")

    sizes = {entry["path"]: entry["size"] for entry in manifest["files"]}
    assert sizes["database/meeting.db"] == (folder / "database" / "meeting.db").stat().st_size
    assert sizes["recordings/phong-a/buoi1.webm"] == 700
    assert sizes["recordings/buoi2.webm"] == 350
    assert "manifest.json" not in sizes
    assert manifest["total_bytes"] == sum(sizes.values())


def test_sao_luu_khong_chep_video_khi_bo_qua(workspace):
    folder = do_backup(workspace, skip_recordings=True)

    manifest = load_manifest(folder)
    assert manifest["skip_recordings"] is True
    assert manifest["recording_count"] == 0
    assert not (folder / "recordings").exists()
    assert (folder / "database" / "meeting.db").is_file()


def test_sao_luu_sao_chep_cay_thu_muc_video(workspace):
    folder = do_backup(workspace)

    assert (folder / "recordings" / "phong-a" / "buoi1.webm").read_bytes() == b"video-1" * 100
    assert (folder / "recordings" / "buoi2.webm").read_bytes() == b"video-2" * 50


def test_sao_luu_thieu_thu_muc_video_chi_canh_bao(workspace):
    result = run_backup(
        workspace["dest"],
        database_url=workspace["url"],
        recordings_path=str(workspace["root"] / "khong-co"),
        now=MOMENT,
    )

    assert result["recording_count"] == 0
    assert len(result["warnings"]) == 1
    assert load_manifest(result["folder"])["recording_count"] == 0


def test_khong_ghi_de_ban_sao_luu_da_ton_tai(workspace):
    do_backup(workspace)

    with pytest.raises(FileExistsError):
        do_backup(workspace)


def test_khoi_phuc_tra_lai_du_lieu_va_video(workspace):
    folder = do_backup(workspace)
    write_notes(workspace["url"], ["da sua", "them moi"])
    (workspace["recordings"] / "buoi2.webm").unlink()
    (workspace["recordings"] / "moi.webm").write_bytes(b"new")

    assert run_restore(folder, database_url=workspace["url"], recordings_to=workspace["recordings"], assume_yes=True)

    assert read_notes(workspace["url"]) == ["ban dau 1", "ban dau 2"]
    assert (workspace["recordings"] / "buoi2.webm").read_bytes() == b"video-2" * 50
    assert (workspace["recordings"] / "phong-a" / "buoi1.webm").read_bytes() == b"video-1" * 100
    assert (workspace["recordings"] / "moi.webm").read_bytes() == b"new"


def test_khoi_phuc_giu_lai_file_db_cu(workspace):
    folder = do_backup(workspace)
    write_notes(workspace["url"], ["da sua", "them moi"])

    assert run_restore(folder, database_url=workspace["url"], assume_yes=True)

    kept = list(workspace["db_file"].parent.glob("meeting.db.truoc-khoi-phuc-*"))
    assert len(kept) == 1
    assert read_notes(sqlite_url(kept[0])) == ["da sua", "them moi"]
    assert read_notes(workspace["url"]) == ["ban dau 1", "ban dau 2"]


def test_restore_sqlite_dung_duoc_truc_tiep(workspace):
    folder = do_backup(workspace)
    write_notes(workspace["url"], ["khac"])

    moved = restore_sqlite(workspace["url"], folder / "database" / "meeting.db", stamp="thu")

    assert len(moved) == 1
    assert read_notes(workspace["url"]) == ["ban dau 1", "ban dau 2"]


def test_huy_xac_nhan_thi_khong_thay_doi_gi(workspace):
    folder = do_backup(workspace)
    write_notes(workspace["url"], ["da sua"])

    done = run_restore(folder, database_url=workspace["url"], confirm=lambda prompt: "khong")

    assert done is False
    assert read_notes(workspace["url"]) == ["da sua"]
    assert not list(workspace["db_file"].parent.glob("meeting.db.truoc-khoi-phuc-*"))


def test_xac_nhan_bang_input_chap_nhan_yes(workspace):
    folder = do_backup(workspace)
    write_notes(workspace["url"], ["da sua"])

    done = run_restore(
        folder,
        database_url=workspace["url"],
        recordings_to=workspace["recordings"],
        confirm=lambda prompt: " YES ",
    )

    assert done is True
    assert read_notes(workspace["url"]) == ["ban dau 1", "ban dau 2"]


def test_thieu_file_video_thi_tu_choi_khoi_phuc(workspace):
    folder = do_backup(workspace)
    write_notes(workspace["url"], ["da sua"])
    (folder / "recordings" / "buoi2.webm").unlink()

    with pytest.raises(ValueError, match="buoi2.webm"):
        run_restore(folder, database_url=workspace["url"], recordings_to=workspace["recordings"], assume_yes=True)

    assert read_notes(workspace["url"]) == ["da sua"]


def test_sai_dung_luong_thi_tu_choi_khoi_phuc(workspace):
    folder = do_backup(workspace)
    (folder / "recordings" / "buoi2.webm").write_bytes(b"hong")

    with pytest.raises(ValueError, match="sai dung lượng"):
        run_restore(folder, database_url=workspace["url"], recordings_to=workspace["recordings"], assume_yes=True)


def test_thieu_manifest_thi_bao_loi(workspace):
    folder = do_backup(workspace)
    (folder / "manifest.json").unlink()

    with pytest.raises(FileNotFoundError, match="manifest.json"):
        run_restore(folder, database_url=workspace["url"], assume_yes=True)


def test_khac_loai_co_so_du_lieu_thi_tu_choi(workspace):
    folder = do_backup(workspace)
    manifest_path = folder / "manifest.json"
    manifest = load_manifest(folder)
    manifest["db_type"] = "mssql"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="SQL Server"):
        run_restore(folder, database_url=workspace["url"], assume_yes=True)
