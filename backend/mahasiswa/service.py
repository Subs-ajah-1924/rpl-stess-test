"""Modul Mahasiswa: baca data dan aturan batas SKS dari database."""
from db import SessionLocal
from models import Mahasiswa, User


def get_mahasiswa(nim: str) -> dict | None:
    with SessionLocal() as session:
        mhs = session.get(Mahasiswa, nim)
        if mhs is None:
            return None
        user = session.get(User, nim)
        return {
            "nim": mhs.nim,
            "nama": user.nama if user else "",
            "ips": mhs.ips,
            "ipk": mhs.ipk,
            "prodi": mhs.prodi,
            "semester": mhs.semester,
            "aktif": mhs.aktif,
            "dosen_wali_id": mhs.dosen_wali_id,
        }


def cek_status_aktif(nim: str) -> bool:
    with SessionLocal() as session:
        mhs = session.get(Mahasiswa, nim)
        return bool(mhs and mhs.aktif)


def get_batas_sks(nim: str) -> int:
    with SessionLocal() as session:
        mhs = session.get(Mahasiswa, nim)
        if mhs is None:
            return 18
        if mhs.ips >= 3.0:
            return 24
        if mhs.ips >= 2.5:
            return 21
        return 18
