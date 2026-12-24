"""Modul Mata Kuliah: CRUD kelas dan deteksi jadwal bentrok."""
from sqlalchemy import select

from db import SessionLocal
from models import Kelas, KRSItem

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat"]


class GagalKelas(Exception):
    def __init__(self, pesan: str, kode: int = 400):
        super().__init__(pesan)
        self.pesan = pesan
        self.kode = kode


def kelas_to_dict(kelas: Kelas) -> dict:
    try:
        hari_index = HARI.index(kelas.hari)
    except ValueError:
        hari_index = 0
    return {
        "id": kelas.id_kelas,
        "id_kelas": kelas.id_kelas,
        "kode": kelas.kode,
        "kelas": kelas.kelas,
        "nama": kelas.nama,
        "sks": kelas.sks,
        "smt": kelas.smt,
        "kapasitas": kelas.kapasitas,
        "terisi": kelas.terisi,
        "sisa_kuota": max(0, kelas.kapasitas - kelas.terisi),
        "hari": kelas.hari,
        "hari_index": hari_index,
        "mulai": kelas.mulai,
        "selesai": kelas.selesai,
        "ruang": kelas.ruang,
        "dosen": kelas.dosen,
    }


def get_kelas(id_kelas: str) -> dict | None:
    with SessionLocal() as session:
        kelas = session.get(Kelas, id_kelas)
        return kelas_to_dict(kelas) if kelas else None


def get_daftar_kelas() -> list[dict]:
    with SessionLocal() as session:
        rows = session.scalars(select(Kelas).order_by(Kelas.id_kelas)).all()
        return [kelas_to_dict(kelas) for kelas in rows]


def _validasi_jadwal(sks: int, kapasitas: int, mulai: int, selesai: int) -> None:
    if sks <= 0:
        raise GagalKelas("SKS harus lebih dari 0", 400)
    if kapasitas <= 0:
        raise GagalKelas("Kapasitas harus lebih dari 0", 400)
    if selesai <= mulai:
        raise GagalKelas("Jam selesai harus setelah jam mulai", 400)


def tambah_kelas(
    id_kelas: str,
    nama: str,
    sks: int,
    kapasitas: int,
    hari: str,
    mulai: int,
    selesai: int,
    *,
    kode: str | None = None,
    kelas: str | None = None,
    smt: int = 6,
    ruang: str = "",
    dosen: str = "",
) -> dict:
    _validasi_jadwal(sks, kapasitas, mulai, selesai)
    with SessionLocal() as session:
        if session.get(Kelas, id_kelas) is not None:
            raise GagalKelas(f"Kelas {id_kelas} sudah ada", 409)
        model = Kelas(
            id_kelas=id_kelas,
            kode=kode or "",
            kelas=kelas or "",
            nama=nama,
            sks=sks,
            smt=smt,
            kapasitas=kapasitas,
            terisi=0,
            hari=hari,
            mulai=mulai,
            selesai=selesai,
            ruang=ruang,
            dosen=dosen,
        )
        session.add(model)
        session.commit()
        session.refresh(model)
        return kelas_to_dict(model)


def update_kelas(
    id_kelas: str,
    nama: str,
    sks: int,
    kapasitas: int,
    hari: str,
    mulai: int,
    selesai: int,
    *,
    kode: str | None = None,
    kelas: str | None = None,
    smt: int = 6,
    ruang: str = "",
    dosen: str = "",
) -> dict:
    _validasi_jadwal(sks, kapasitas, mulai, selesai)
    with SessionLocal() as session:
        model = session.get(Kelas, id_kelas)
        if model is None:
            raise GagalKelas(f"Kelas {id_kelas} tidak ditemukan", 404)
        if kapasitas < model.terisi:
            raise GagalKelas(
                f"Kapasitas tidak boleh kurang dari jumlah terisi ({model.terisi})",
                409,
            )
        model.kode = kode or ""
        model.kelas = kelas or ""
        model.nama = nama
        model.sks = sks
        model.smt = smt
        model.kapasitas = kapasitas
        model.hari = hari
        model.mulai = mulai
        model.selesai = selesai
        model.ruang = ruang
        model.dosen = dosen
        session.commit()
        session.refresh(model)
        return kelas_to_dict(model)


def hapus_kelas(id_kelas: str) -> None:
    with SessionLocal() as session:
        model = session.get(Kelas, id_kelas)
        if model is None:
            raise GagalKelas(f"Kelas {id_kelas} tidak ditemukan", 404)
        dipakai = session.scalar(
            select(KRSItem.id).where(KRSItem.id_kelas == id_kelas).limit(1)
        )
        if dipakai is not None:
            raise GagalKelas(
                "Kelas sudah ada di KRS mahasiswa, tidak bisa dihapus", 409
            )
        session.delete(model)
        session.commit()


def cek_bentrok(daftar_id: list[str]) -> bool:
    if len(daftar_id) < 2:
        return False
    with SessionLocal() as session:
        rows = session.scalars(
            select(Kelas).where(Kelas.id_kelas.in_(daftar_id))
        ).all()
        for index, first in enumerate(rows):
            for second in rows[index + 1 :]:
                if (
                    first.hari == second.hari
                    and first.mulai < second.selesai
                    and second.mulai < first.selesai
                ):
                    return True
        return False
