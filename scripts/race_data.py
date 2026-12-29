#!/usr/bin/env python3
"""Create, inspect, and remove isolated SIAKAD KRS race-test data."""

import argparse
import bcrypt
import json
import os
from pathlib import Path
import re
import secrets
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_ROOT))

from db import SessionLocal  # noqa: E402
from models import Kelas, KRSItem, KRSStatus, Mahasiswa, User  # noqa: E402
from sqlalchemy import delete, func, select  # noqa: E402

RUN_ID_PATTERN = re.compile(r"^[a-z0-9]{4,12}$")


def validate_run_id(run_id: str) -> str:
    if not isinstance(run_id, str) or RUN_ID_PATTERN.fullmatch(run_id) is None:
        raise ValueError("run ID must contain 4-12 lowercase letters or digits")
    return run_id


def _student_prefix(run_id: str) -> str:
    return f"st{validate_run_id(run_id)}"


def _class_id(run_id: str) -> str:
    return f"kt{validate_run_id(run_id)}"


def _student_ids_for_run(session, run_id: str) -> list[str]:
    prefix = _student_prefix(run_id)
    pattern = re.compile(rf"^{re.escape(prefix)}\d{{4}}$")
    return [
        user_id
        for user_id in session.scalars(select(User.id).where(User.id.like(f"{prefix}%")))
        if pattern.fullmatch(user_id)
    ]


def _credential_paths(run_id: str, path: Path) -> tuple[Path, Path]:
    final_path = Path(path)
    expected_name = f"race-users-{run_id}.json"
    if final_path.name != expected_name:
        raise ValueError(f"credentials file name must be {expected_name}")
    return final_path, final_path.with_name(f".{expected_name}.pending")


def _stage_credentials(path: Path, credentials: list[dict]) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(credentials, output, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        path.chmod(0o600)
    except Exception:
        path.unlink(missing_ok=True)
        raise


def create_test_data(run_id: str, students: int, credentials_file: Path) -> dict:
    run_id = validate_run_id(run_id)
    if not isinstance(students, int) or isinstance(students, bool) or not 2 <= students <= 1000:
        raise ValueError("students must be an integer from 2 through 1000")

    prefix = _student_prefix(run_id)
    student_ids = [f"{prefix}{number:04d}" for number in range(1, students + 1)]
    class_id = _class_id(run_id)
    final_credentials_file, pending_credentials_file = _credential_paths(run_id, credentials_file)
    if final_credentials_file.exists() or pending_credentials_file.exists():
        raise FileExistsError("credentials file or pending file already exists")
    credentials = [
        {"nim": nim, "password": secrets.token_urlsafe(18)} for nim in student_ids
    ]
    _stage_credentials(pending_credentials_file, credentials)

    try:
        with SessionLocal.begin() as session:
            for entry in credentials:
                session.add(User(
                    id=entry["nim"],
                    password_hash=bcrypt.hashpw(
                        entry["password"].encode(), bcrypt.gensalt()
                    ).decode(),
                    role="mahasiswa",
                    nama=f"Mahasiswa Uji {run_id} {entry['nim'][-4:]}",
                ))
                session.add(Mahasiswa(
                    nim=entry["nim"],
                    ips=3.5,
                    ipk=3.5,
                    prodi="Teknik Informatika",
                    semester=6,
                    aktif=True,
                ))
            session.add(Kelas(
                id_kelas=class_id,
                kode=f"RT{run_id[:8]}",
                kelas="RT",
                nama=f"Kelas Uji Race {run_id}",
                sks=1,
                smt=6,
                kapasitas=1,
                terisi=0,
                hari="Senin",
                mulai=8,
                selesai=9,
                ruang="UJI-RACE",
                dosen="Uji Beban",
            ))
    except Exception:
        pending_credentials_file.unlink(missing_ok=True)
        raise

    try:
        os.link(pending_credentials_file, final_credentials_file)
    except Exception:
        pending_credentials_file.unlink(missing_ok=True)
        cleanup_test_data(run_id)
        raise
    pending_credentials_file.unlink(missing_ok=True)

    return {
        "run_id": run_id,
        "student_count": students,
        "student_ids": student_ids,
        "class_id": class_id,
        "credentials_file": str(final_credentials_file),
    }


def inspect_test_data(run_id: str) -> dict:
    run_id = validate_run_id(run_id)
    class_id = _class_id(run_id)
    with SessionLocal() as session:
        student_ids = _student_ids_for_run(session, run_id)
        test_class = session.get(Kelas, class_id)
        if test_class is None:
            class_info = None
        else:
            item_count = session.scalar(
                select(func.count()).select_from(KRSItem).where(KRSItem.id_kelas == class_id)
            )
            class_info = {
                "id_kelas": class_id,
                "kapasitas": test_class.kapasitas,
                "terisi": test_class.terisi,
                "krs_item_count": item_count or 0,
            }
        return {
            "run_id": run_id,
            "student_count": len(student_ids),
            "student_ids": student_ids,
            "class": class_info,
        }


def cleanup_test_data(run_id: str, credentials_file: Path | None = None) -> dict:
    run_id = validate_run_id(run_id)
    class_id = _class_id(run_id)
    prefix = _student_prefix(run_id)
    with SessionLocal.begin() as session:
        student_ids = _student_ids_for_run(session, run_id)
        if student_ids:
            session.execute(delete(KRSItem).where(KRSItem.nim.in_(student_ids)))
            session.execute(delete(KRSStatus).where(KRSStatus.nim.in_(student_ids)))
            session.execute(delete(Mahasiswa).where(Mahasiswa.nim.in_(student_ids)))
            session.execute(delete(User).where(User.id.in_(student_ids)))
        class_result = session.execute(delete(Kelas).where(Kelas.id_kelas == class_id))
        deleted_classes = class_result.rowcount or 0
    result = {"deleted_students": len(student_ids), "deleted_classes": deleted_classes}
    if credentials_file is not None:
        final_path, pending_path = _credential_paths(run_id, credentials_file)
        existed = final_path.exists() or pending_path.exists()
        final_path.unlink(missing_ok=True)
        pending_path.unlink(missing_ok=True)
        result["deleted_credentials"] = existed
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("--run-id", required=True)
    create.add_argument("--students", required=True, type=int)
    create.add_argument("--credentials-file", required=True, type=Path)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--run-id", required=True)
    cleanup = commands.add_parser("cleanup")
    cleanup.add_argument("--run-id", required=True)
    cleanup.add_argument("--credentials-file", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "create":
            result = create_test_data(args.run_id, args.students, args.credentials_file)
        elif args.command == "inspect":
            result = inspect_test_data(args.run_id)
        else:
            result = cleanup_test_data(args.run_id, args.credentials_file)
    except Exception as error:
        print(f"race data {args.command} failed ({type(error).__name__})", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
