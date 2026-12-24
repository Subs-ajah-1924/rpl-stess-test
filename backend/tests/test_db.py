"""Tes unit untuk persistensi PostgreSQL dan konsistensi kuota."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select

from db import SessionLocal, engine


def test_login_reads_persisted_user():
    from auth.service import login

    user = login("2310512001", "mahasiswa123")
    assert user is not None
    assert user["role"] == "mahasiswa"
    assert login("2310512001", "salah") is None


def test_enrollment_is_persisted_in_database():
    from models import KRSStatus, Kelas, KRSItem
    from pendaftaran.service import ambil_kelas

    result = ambil_kelas("2310512001", "IF602-A")
    assert result["sisa_kuota"] == 13

    with SessionLocal() as session:
        item = session.execute(
            select(KRSItem).where(
                KRSItem.nim == "2310512001",
                KRSItem.id_kelas == "IF602-A",
            )
        ).scalar_one_or_none()
        kelas = session.get(Kelas, "IF602-A")
        status = session.get(KRSStatus, "2310512001")

    assert item is not None
    assert kelas.terisi == 32
    assert status.status == "draf"


def test_concurrent_enrollment_never_overbooks_quota():
    if engine.dialect.name != "postgresql":
        pytest.skip("uji race condition memerlukan PostgreSQL")

    from models import KRSItem, Kelas, Mahasiswa, User
    from mata_kuliah.service import tambah_kelas
    from pendaftaran.service import GagalDaftar, ambil_kelas

    tambah_kelas("RACE-01", "Kelas Race", 2, 5, "Rabu", 13, 15)

    nims = [f"TEST-{i:02d}" for i in range(20)]
    with SessionLocal() as session:
        for nim in nims:
            session.add(
                User(id=nim, password_hash="x", role="mahasiswa", nama=f"Uji {nim}")
            )
            session.flush()
            session.add(
                Mahasiswa(
                    nim=nim,
                    ips=3.5,
                    ipk=3.5,
                    prodi="Teknik Informatika",
                    semester=6,
                    aktif=True,
                )
            )
        session.commit()

    def enroll(nim: str):
        try:
            ambil_kelas(nim, "RACE-01")
            return "ok"
        except GagalDaftar as exc:
            return exc.kode

    with ThreadPoolExecutor(max_workers=20) as executor:
        results = list(executor.map(enroll, nims))

    assert results.count("ok") == 5
    assert results.count(409) == 15

    with SessionLocal() as session:
        kelas = session.get(Kelas, "RACE-01")
        items = session.execute(
            select(KRSItem).where(KRSItem.id_kelas == "RACE-01")
        ).scalars().all()

    assert kelas.terisi == 5
    assert len(items) == 5
