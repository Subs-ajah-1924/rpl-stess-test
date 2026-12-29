import json
from pathlib import Path
import stat
import sys

import bcrypt
import pytest
from sqlalchemy import event, select

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from db import SessionLocal, engine  # noqa: E402
from models import Kelas, Mahasiswa, User  # noqa: E402
from race_data import cleanup_test_data, create_test_data, inspect_test_data  # noqa: E402


def test_race_data_lifecycle_is_scoped_and_idempotent(tmp_path):
    run_id = "race20261226"
    credentials_file = tmp_path / f"race-users-{run_id}.json"
    with SessionLocal() as session:
        seeded_users = set(session.scalars(select(User.id)).all())
        seeded_classes = set(session.scalars(select(Kelas.id_kelas)).all())

    created = create_test_data(run_id, 4, credentials_file)
    credentials = json.loads(credentials_file.read_text())
    assert created["student_count"] == 4
    assert len(credentials) == 4
    assert stat.S_IMODE(credentials_file.stat().st_mode) == 0o600
    assert {entry["nim"] for entry in credentials} == set(created["student_ids"])

    with SessionLocal() as session:
        test_users = session.scalars(
            select(User).where(User.id.in_(created["student_ids"]))
        ).all()
        assert len(test_users) == 4
        assert all(user.role == "mahasiswa" for user in test_users)
        assert all(
            bcrypt.checkpw(
                entry["password"].encode(),
                session.get(User, entry["nim"]).password_hash.encode(),
            )
            for entry in credentials
        )
        students = session.scalars(
            select(Mahasiswa).where(Mahasiswa.nim.in_(created["student_ids"]))
        ).all()
        assert len(students) == 4 and all(student.aktif for student in students)
        test_class = session.get(Kelas, created["class_id"])
        assert test_class is not None
        assert (test_class.kapasitas, test_class.terisi) == (1, 0)
        assert seeded_users <= {user.id for user in session.scalars(select(User)).all()}
        assert seeded_classes <= set(session.scalars(select(Kelas.id_kelas)).all())

    inspected = inspect_test_data(run_id)
    assert inspected["student_count"] == 4
    assert inspected["class"] == {
        "id_kelas": created["class_id"],
        "kapasitas": 1,
        "terisi": 0,
        "krs_item_count": 0,
    }
    assert "password" not in json.dumps(inspected)

    cleanup_result = cleanup_test_data(run_id, credentials_file)
    assert cleanup_result["deleted_students"] == 4
    assert cleanup_result["deleted_classes"] == 1
    assert cleanup_result["deleted_credentials"] is True
    assert not credentials_file.exists()
    assert not credentials_file.with_name(f".{credentials_file.name}.pending").exists()
    assert cleanup_test_data(run_id, credentials_file) == {
        "deleted_students": 0,
        "deleted_classes": 0,
        "deleted_credentials": False,
    }
    with SessionLocal() as session:
        assert set(session.scalars(select(User.id)).all()) == seeded_users
        assert set(session.scalars(select(Kelas.id_kelas)).all()) == seeded_classes


def test_malformed_run_id_is_rejected_before_database_changes(tmp_path):
    credentials_file = tmp_path / "race-users-raceunsafe.json"
    with SessionLocal() as session:
        before_users = set(session.scalars(select(User.id)).all())
        before_classes = set(session.scalars(select(Kelas.id_kelas)).all())

    with pytest.raises(ValueError, match="run ID"):
        create_test_data("race-unsafe", 2, credentials_file)

    assert not credentials_file.exists()
    with SessionLocal() as session:
        assert set(session.scalars(select(User.id)).all()) == before_users
        assert set(session.scalars(select(Kelas.id_kelas)).all()) == before_classes


def test_credentials_are_not_published_before_database_commit(tmp_path):
    run_id = "atomicrace26"
    credentials_file = tmp_path / f"race-users-{run_id}.json"
    visible_during_insert = []

    def observe_insert(connection, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("INSERT INTO"):
            visible_during_insert.append(credentials_file.exists())

    event.listen(engine, "before_cursor_execute", observe_insert)
    try:
        create_test_data(run_id, 2, credentials_file)
    finally:
        event.remove(engine, "before_cursor_execute", observe_insert)

    assert visible_during_insert
    assert not any(visible_during_insert)
    cleanup_test_data(run_id, credentials_file)


def test_cleanup_removes_pending_credentials_after_interrupted_create(tmp_path):
    run_id = "pendrace26"
    credentials_file = tmp_path / f"race-users-{run_id}.json"
    pending_file = credentials_file.with_name(f".{credentials_file.name}.pending")
    pending_file.write_text('{"nim":"disposable","password":"temporary"}')
    pending_file.chmod(0o600)

    result = cleanup_test_data(run_id, credentials_file)

    assert result["deleted_credentials"] is True
    assert not pending_file.exists()
