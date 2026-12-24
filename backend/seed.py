"""Seed data awal untuk SIAKAD KRS PoC (selaras dengan akun demo frontend)."""
import bcrypt
from sqlalchemy import select

from db import Base, SessionLocal, engine
import models  # noqa: F401

USER_PASSWORD = {
    "admin": "admin123",
    "dosen": "dosen123",
    "2310512001": "mahasiswa123",
    "2310512014": "mahasiswa123",
    "2310512027": "mahasiswa123",
}

DOSEN_NIDN = "dosen"
DOSEN_NAMA = "Dr. Sari Widyaningrum, M.Kom."

MAHASISWA_SEED = [
    {
        "nim": "2310512001",
        "nama": "Raka Pratama",
        "prodi": "Teknik Informatika",
        "semester": 6,
        "ips": 3.42,
        "ipk": 3.35,
        "aktif": True,
    },
    {
        "nim": "2310512014",
        "nama": "Nadia Kusuma",
        "prodi": "Teknik Informatika",
        "semester": 6,
        "ips": 3.71,
        "ipk": 3.64,
        "aktif": True,
    },
    {
        "nim": "2310512027",
        "nama": "Bagas Wicaksono",
        "prodi": "Teknik Informatika",
        "semester": 6,
        "ips": 2.68,
        "ipk": 2.81,
        "aktif": True,
    },
]

# id_kelas, kode, kelas, nama, sks, smt, kapasitas, terisi, hari, mulai, selesai, ruang, dosen
KELAS_SEED = [
    ("IF601-A", "IF601", "A", "Rekayasa Perangkat Lunak", 3, 6, 40, 37, "Senin", 480, 630, "Lab 301", "Dr. Andi Saputra"),
    ("IF601-B", "IF601", "B", "Rekayasa Perangkat Lunak", 3, 6, 40, 40, "Rabu", 780, 930, "R. 204", "Dr. Andi Saputra"),
    ("IF602-A", "IF602", "A", "Kecerdasan Buatan", 3, 6, 45, 31, "Selasa", 480, 630, "R. 202", "Dr. Maya Lestari"),
    ("IF603-A", "IF603", "A", "Pemrograman Web Lanjut", 3, 6, 35, 22, "Rabu", 480, 630, "Lab 302", "Rizky Ananda, M.T."),
    ("IF604-A", "IF604", "A", "Keamanan Informasi", 3, 6, 40, 28, "Kamis", 600, 750, "R. 105", "Dr. Hendra Gunawan"),
    ("IF605-A", "IF605", "A", "Komputasi Awan", 3, 6, 30, 19, "Senin", 540, 690, "Lab 303", "Fajar Nugroho, M.Kom."),
    ("IF606-A", "IF606", "A", "Interaksi Manusia dan Komputer", 2, 6, 45, 26, "Jumat", 480, 580, "R. 201", "Intan Permata, M.Ds."),
    ("IF607-A", "IF607", "A", "Metodologi Penelitian", 2, 6, 50, 33, "Selasa", 780, 880, "R. 203", DOSEN_NAMA),
    ("IF608-A", "IF608", "A", "Data Mining", 3, 6, 35, 24, "Kamis", 780, 930, "Lab 301", "Dr. Maya Lestari"),
    ("UM601-A", "UM601", "A", "Kewirausahaan", 2, 6, 80, 54, "Jumat", 780, 880, "Aula 2", "Yudi Prasetyo, M.M."),
]


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def seed_data() -> None:
    """Isi data awal hanya jika database masih kosong."""
    with SessionLocal() as session:
        if session.get(models.User, "admin") is None:
            session.add_all(
                [
                    models.User(
                        id="admin",
                        password_hash=_hash(USER_PASSWORD["admin"]),
                        role="admin",
                        nama="Dimas Hartono",
                    ),
                    models.User(
                        id=DOSEN_NIDN,
                        password_hash=_hash(USER_PASSWORD["dosen"]),
                        role="dosen",
                        nama=DOSEN_NAMA,
                    ),
                ]
            )
            session.flush()

            for mhs in MAHASISWA_SEED:
                nim = mhs["nim"]
                session.add(
                    models.User(
                        id=nim,
                        password_hash=_hash(USER_PASSWORD[nim]),
                        role="mahasiswa",
                        nama=mhs["nama"],
                    )
                )
                session.flush()
                session.add(
                    models.Mahasiswa(
                        nim=nim,
                        ips=mhs["ips"],
                        ipk=mhs["ipk"],
                        prodi=mhs["prodi"],
                        semester=mhs["semester"],
                        aktif=mhs["aktif"],
                        dosen_wali_id=DOSEN_NIDN,
                    )
                )

            for row in KELAS_SEED:
                (
                    id_kelas, kode, kelas, nama, sks, smt, kapasitas,
                    terisi, hari, mulai, selesai, ruang, dosen,
                ) = row
                session.add(
                    models.Kelas(
                        id_kelas=id_kelas,
                        kode=kode,
                        kelas=kelas,
                        nama=nama,
                        sks=sks,
                        smt=smt,
                        kapasitas=kapasitas,
                        terisi=terisi,
                        hari=hari,
                        mulai=mulai,
                        selesai=selesai,
                        ruang=ruang,
                        dosen=dosen,
                    )
                )

        existing_ids = set(session.scalars(select(models.BenchmarkRecord.id)).all())
        session.add_all(
            models.BenchmarkRecord(
                id=index,
                payload=f"benchmark-row-{index:04d}",
                weight=(index % 13) + 1,
            )
            for index in range(1, 101)
            if index not in existing_ids
        )

        session.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    seed_data()
    print("Seed database selesai.")
