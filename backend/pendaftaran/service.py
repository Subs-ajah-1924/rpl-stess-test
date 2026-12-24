"""Modul Kuota/Pendaftaran: logika KRS dengan transaksi PostgreSQL."""
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from db import SessionLocal
from models import Kelas, KRSItem, KRSStatus, Mahasiswa, User
import mata_kuliah


class GagalDaftar(Exception):
    def __init__(self, pesan: str, kode: int = 409):
        super().__init__(pesan)
        self.pesan = pesan
        self.kode = kode


LOCKED_STATUSES = ("diajukan", "disetujui")


def _today() -> str:
    return date.today().isoformat()


def _batas_sks(ips: float) -> int:
    if ips >= 3.0:
        return 24
    if ips >= 2.5:
        return 21
    return 18


def _status_row(session, nim: str) -> KRSStatus | None:
    return session.get(KRSStatus, nim)


def _krs_status(session, nim: str) -> str:
    row = _status_row(session, nim)
    return row.status if row else "draf"


def ambil_kelas(nim: str, id_kelas: str) -> dict:
    # Satu session/transaksi per request: hindari nested session yang
    # menghabiskan connection pool saat banyak request menunggu row lock.
    with SessionLocal() as session:
        mhs = session.get(Mahasiswa, nim)
        if mhs is None or not mhs.aktif:
            raise GagalDaftar("Mahasiswa tidak ditemukan atau tidak aktif", 403)

        status = _status_row(session, nim)
        if status is not None and status.status in LOCKED_STATUSES:
            raise GagalDaftar("KRS sedang dikunci", 409)

        kelas = session.execute(
            select(Kelas).where(Kelas.id_kelas == id_kelas).with_for_update()
        ).scalar_one_or_none()
        if kelas is None:
            raise GagalDaftar("Kelas tidak ditemukan", 404)

        existing = session.execute(
            select(KRSItem).where(
                KRSItem.nim == nim,
                KRSItem.id_kelas == id_kelas,
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise GagalDaftar("Kelas sudah diambil", 409)

        if kelas.terisi >= kelas.kapasitas:
            raise GagalDaftar("Kuota kelas penuh", 409)

        taken = session.execute(
            select(Kelas)
            .join(KRSItem, KRSItem.id_kelas == Kelas.id_kelas)
            .where(KRSItem.nim == nim)
        ).scalars().all()
        taken_ids = [item.id_kelas for item in taken]
        total_sks = sum(item.sks for item in taken) + kelas.sks

        if total_sks > _batas_sks(mhs.ips):
            raise GagalDaftar("Melebihi batas SKS", 409)
        for item in taken:
            if (
                item.hari == kelas.hari
                and item.mulai < kelas.selesai
                and kelas.mulai < item.selesai
            ):
                raise GagalDaftar("Jadwal bentrok", 409)

        result = session.execute(
            update(Kelas)
            .where(Kelas.id_kelas == id_kelas, Kelas.terisi < Kelas.kapasitas)
            .values(terisi=Kelas.terisi + 1)
        )
        if result.rowcount != 1:
            raise GagalDaftar("Kuota kelas penuh", 409)

        session.add(KRSItem(nim=nim, id_kelas=id_kelas))
        if status is None:
            status = KRSStatus(nim=nim, status="draf", catatan="", tanggal="")
            session.add(status)
        # Status revisi tetap dipertahankan sampai mahasiswa mengajukan ulang.
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise GagalDaftar("Kelas sudah diambil", 409)

        session.refresh(kelas)
        return {
            "nim": nim,
            "krs": taken_ids + [id_kelas],
            "total_sks": total_sks,
            "sisa_kuota": max(0, kelas.kapasitas - kelas.terisi),
            "status": status.status,
        }


def batal_kelas(nim: str, id_kelas: str) -> None:
    with SessionLocal() as session:
        status = _status_row(session, nim)
        if status is not None and status.status in LOCKED_STATUSES:
            raise GagalDaftar("KRS sedang dikunci", 409)

        item = session.execute(
            select(KRSItem)
            .where(
                KRSItem.nim == nim,
                KRSItem.id_kelas == id_kelas,
            )
            .with_for_update()
        ).scalar_one_or_none()
        if item is None:
            raise GagalDaftar("Kelas tidak ditemukan di KRS mahasiswa", 404)

        kelas = session.execute(
            select(Kelas).where(Kelas.id_kelas == id_kelas).with_for_update()
        ).scalar_one_or_none()
        session.delete(item)
        if kelas is not None and kelas.terisi > 0:
            kelas.terisi -= 1
        session.commit()


def ajukan_krs(nim: str) -> None:
    with SessionLocal() as session:
        has_item = session.scalar(
            select(KRSItem.id).where(KRSItem.nim == nim).limit(1)
        )
        if has_item is None:
            raise GagalDaftar("Ambil minimal satu mata kuliah", 409)
        status = _status_row(session, nim)
        if status is None:
            status = KRSStatus(nim=nim, status="draf", catatan="", tanggal="")
            session.add(status)
        if status.status in LOCKED_STATUSES:
            raise GagalDaftar("KRS sudah diajukan atau disetujui", 409)
        status.status = "diajukan"
        status.catatan = ""
        status.tanggal = _today()
        session.commit()


def validasi_krs(nim: str, status: bool, catatan: str | None = None) -> None:
    with SessionLocal() as session:
        has_item = session.scalar(
            select(KRSItem.id).where(KRSItem.nim == nim).limit(1)
        )
        if has_item is None:
            raise GagalDaftar("Mahasiswa belum mengisi KRS", 404)
        row = _status_row(session, nim)
        if row is None:
            row = KRSStatus(nim=nim, status="draf", catatan="", tanggal="")
            session.add(row)
        if row.status != "diajukan":
            raise GagalDaftar("KRS belum diajukan", 409)
        if status:
            row.status = "disetujui"
            row.catatan = ""
            row.tanggal = _today()
        else:
            note = (catatan or "").strip()
            if not note:
                raise GagalDaftar(
                    "Tulis catatan agar mahasiswa tahu apa yang perlu diperbaiki",
                    400,
                )
            row.status = "revisi"
            row.catatan = note
            row.tanggal = _today()
        session.commit()


def _kelas_mahasiswa(session, nim: str) -> list[dict]:
    rows = session.execute(
        select(Kelas)
        .join(KRSItem, KRSItem.id_kelas == Kelas.id_kelas)
        .where(KRSItem.nim == nim)
        .order_by(KRSItem.id)
    ).scalars().all()
    return [mata_kuliah.kelas_to_dict(kelas) for kelas in rows]


def get_krs_mahasiswa(nim: str) -> dict:
    with SessionLocal() as session:
        kelas_detail = _kelas_mahasiswa(session, nim)
        row = _status_row(session, nim)
        status = row.status if row else "draf"
        return {
            "nim": nim,
            "daftar_kelas": kelas_detail,
            "items": [kelas["id_kelas"] for kelas in kelas_detail],
            "total_sks": sum(kelas["sks"] for kelas in kelas_detail),
            "status": status,
            "tervalidasi": status == "disetujui",
            "catatan": row.catatan if row else "",
            "tanggal": row.tanggal if row else "",
        }


def get_perwalian(dosen_id: str) -> list[dict]:
    with SessionLocal() as session:
        rows = session.execute(
            select(Mahasiswa, User)
            .join(User, User.id == Mahasiswa.nim)
            .where(Mahasiswa.dosen_wali_id == dosen_id)
            .order_by(Mahasiswa.nim)
        ).all()
        hasil = []
        for mhs, user in rows:
            kelas_detail = _kelas_mahasiswa(session, mhs.nim)
            status_row = _status_row(session, mhs.nim)
            status = status_row.status if status_row else "draf"
            hasil.append(
                {
                    "nim": mhs.nim,
                    "nama": user.nama,
                    "ips": mhs.ips,
                    "ipk": mhs.ipk,
                    "prodi": mhs.prodi,
                    "semester": mhs.semester,
                    "max_sks": _batas_sks(mhs.ips),
                    "total_sks": sum(k["sks"] for k in kelas_detail),
                    "krs": {
                        "status": status,
                        "catatan": status_row.catatan if status_row else "",
                        "tanggal": status_row.tanggal if status_row else "",
                        "items": [k["id_kelas"] for k in kelas_detail],
                    },
                }
            )
        return hasil


def get_kelas_dengan_kuota() -> list[dict]:
    return mata_kuliah.get_daftar_kelas()
