"""Regression tests for the KRS simulation web/API integration."""
from pathlib import Path
import sys

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)


def login(id_user: str, password: str) -> dict:
    response = client.post(
        "/api/auth/login",
        json={"id_user": id_user, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_frontend_assets_are_served_from_root():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["database"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/css/style.css").status_code == 200
    assert client.get("/css/fonts.css").status_code == 200
    assert client.get("/js/app.js").status_code == 200
    assert client.get("/js/store.js").status_code == 200
    assert client.get("/js/data.js").status_code == 200


def test_login_returns_jwt_and_profile():
    response = client.post(
        "/api/auth/login",
        json={"id_user": "2310512001", "password": "mahasiswa123"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["access_token"]
    assert payload["token_type"] == "bearer"
    user = payload["user"]
    assert user["role"] == "mahasiswa"
    assert user["nim"] == "2310512001"
    assert user["nama"] == "Raka Pratama"
    assert user["prodi"] == "Teknik Informatika"
    assert user["semester"] == 6
    assert user["ips"] == 3.42
    assert user["dosen_wali"]["id"] == "dosen"

    wrong = client.post(
        "/api/auth/login",
        json={"id_user": "2310512001", "password": "salah"},
    )
    assert wrong.status_code == 401

    assert client.get("/api/auth/me").status_code == 401
    me = client.get("/api/auth/me", headers=bearer(payload["access_token"]))
    assert me.status_code == 200
    assert me.json()["user"]["id"] == "2310512001"

    dosen = login("dosen", "dosen123")
    assert dosen["user"]["role"] == "dosen"
    assert dosen["user"]["nama"].startswith("Dr. Sari")


def test_katalog_is_public_and_returns_ui_fields():
    response = client.get("/api/mata-kuliah")
    assert response.status_code == 200
    kelas = next(k for k in response.json() if k["id_kelas"] == "IF602-A")
    assert kelas["kode"] == "IF602"
    assert kelas["kelas"] == "A"
    assert kelas["smt"] == 6
    assert kelas["ruang"] == "R. 202"
    assert kelas["dosen"] == "Dr. Maya Lestari"
    assert kelas["hari"] == "Selasa"
    assert kelas["hari_index"] == 1
    assert kelas["kapasitas"] == 45
    assert kelas["terisi"] == 31
    assert kelas["sisa_kuota"] == 14


def test_krs_enroll_submit_approve_print_flow():
    mhs = bearer(login("2310512001", "mahasiswa123")["access_token"])
    dosen = bearer(login("dosen", "dosen123")["access_token"])

    enroll = client.post(
        "/api/krs/isi",
        json={"nim": "2310512001", "id_kelas": "IF602-A"},
        headers=mhs,
    )
    assert enroll.status_code == 201
    assert enroll.json()["sisa_kuota"] == 13

    duplicate = client.post(
        "/api/krs/isi",
        json={"nim": "2310512001", "id_kelas": "IF602-A"},
        headers=mhs,
    )
    assert duplicate.status_code == 409

    cetak = client.get("/api/krs/cetak/2310512001", headers=mhs)
    assert cetak.status_code == 200
    assert cetak.json()["status"] == "draf"
    assert [k["id_kelas"] for k in cetak.json()["daftar_kelas"]] == ["IF602-A"]

    batal = client.delete(
        "/api/krs/batal",
        params={"nim": "2310512001", "id_kelas": "IF602-A"},
        headers=mhs,
    )
    assert batal.status_code == 200
    katalog = client.get("/api/mata-kuliah").json()
    assert next(k for k in katalog if k["id_kelas"] == "IF602-A")["terisi"] == 31

    assert (
        client.post(
            "/api/krs/isi",
            json={"nim": "2310512001", "id_kelas": "IF602-A"},
            headers=mhs,
        ).status_code
        == 201
    )
    ajukan = client.post("/api/krs/ajukan", json={"nim": "2310512001"}, headers=mhs)
    assert ajukan.status_code == 200

    locked = client.delete(
        "/api/krs/batal",
        params={"nim": "2310512001", "id_kelas": "IF602-A"},
        headers=mhs,
    )
    assert locked.status_code == 409

    validasi = client.post(
        "/api/krs/validasi",
        json={"nim": "2310512001", "status": True},
        headers=dosen,
    )
    assert validasi.status_code == 200

    cetak = client.get("/api/krs/cetak/2310512001", headers=mhs).json()
    assert cetak["status"] == "disetujui"
    assert cetak["tervalidasi"] is True
    assert cetak["tanggal"]


def test_revisi_flow_and_dosen_perwalian_list():
    mhs = bearer(login("2310512014", "mahasiswa123")["access_token"])
    dosen = bearer(login("dosen", "dosen123")["access_token"])

    assert (
        client.post(
            "/api/krs/isi",
            json={"nim": "2310512014", "id_kelas": "IF601-A"},
            headers=mhs,
        ).status_code
        == 201
    )
    assert (
        client.post("/api/krs/ajukan", json={"nim": "2310512014"}, headers=mhs).status_code
        == 200
    )

    daftar = client.get("/api/validasi/mahasiswa", headers=dosen)
    assert daftar.status_code == 200
    row = next(x for x in daftar.json() if x["nim"] == "2310512014")
    assert row["nama"] == "Nadia Kusuma"
    assert row["krs"]["status"] == "diajukan"
    assert row["krs"]["items"] == ["IF601-A"]

    tanpa_catatan = client.post(
        "/api/krs/validasi",
        json={"nim": "2310512014", "status": False, "catatan": ""},
        headers=dosen,
    )
    assert tanpa_catatan.status_code == 400

    revisi = client.post(
        "/api/krs/validasi",
        json={"nim": "2310512014", "status": False, "catatan": "Tambahkan mata kuliah lain"},
        headers=dosen,
    )
    assert revisi.status_code == 200
    cetak = client.get("/api/krs/cetak/2310512014", headers=mhs).json()
    assert cetak["status"] == "revisi"
    assert cetak["catatan"] == "Tambahkan mata kuliah lain"

    tambah = client.post(
        "/api/krs/isi",
        json={"nim": "2310512014", "id_kelas": "IF603-A"},
        headers=mhs,
    )
    assert tambah.status_code == 201
    assert (
        client.post("/api/krs/ajukan", json={"nim": "2310512014"}, headers=mhs).status_code
        == 200
    )
    assert (
        client.post(
            "/api/krs/validasi",
            json={"nim": "2310512014", "status": True},
            headers=dosen,
        ).status_code
        == 200
    )


def test_authorization_rules():
    mhs = bearer(login("2310512001", "mahasiswa123")["access_token"])
    mhs_lain = bearer(login("2310512014", "mahasiswa123")["access_token"])
    dosen = bearer(login("dosen", "dosen123")["access_token"])

    assert (
        client.post(
            "/api/krs/isi",
            json={"nim": "2310512001", "id_kelas": "IF602-A"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/krs/isi",
            json={"nim": "2310512001", "id_kelas": "IF602-A"},
            headers=mhs_lain,
        ).status_code
        == 403
    )
    assert client.get("/api/krs/cetak/2310512001", headers=mhs_lain).status_code == 403
    assert (
        client.post(
            "/api/krs/validasi",
            json={"nim": "2310512001", "status": True},
            headers=mhs,
        ).status_code
        == 403
    )
    assert client.get("/api/validasi/mahasiswa", headers=mhs).status_code == 403
    assert (
        client.post(
            "/api/krs/ajukan",
            json={"nim": "2310512001"},
            headers=dosen,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/admin/mata-kuliah",
            json={
                "id_kelas": "X-01",
                "nama": "X",
                "sks": 2,
                "kapasitas": 10,
                "hari": "Rabu",
                "mulai": 600,
                "selesai": 700,
            },
            headers=dosen,
        ).status_code
        == 403
    )


def test_admin_can_create_update_delete_class_and_enrolled_class_is_locked():
    admin = bearer(login("admin", "admin123")["access_token"])
    mhs = bearer(login("2310512001", "mahasiswa123")["access_token"])

    payload = {
        "id_kelas": "TEST-01",
        "kode": "TEST",
        "kelas": "A",
        "nama": "Mata Kuliah Uji",
        "sks": 2,
        "kapasitas": 10,
        "smt": 6,
        "hari": "Rabu",
        "mulai": 600,
        "selesai": 700,
        "ruang": "R. 101",
        "dosen": "Dosen Uji",
    }
    tambah = client.post("/api/admin/mata-kuliah", json=payload, headers=admin)
    assert tambah.status_code == 200
    katalog = client.get("/api/mata-kuliah").json()
    kelas = next(k for k in katalog if k["id_kelas"] == "TEST-01")
    assert kelas["ruang"] == "R. 101"
    assert kelas["dosen"] == "Dosen Uji"

    duplikat = client.post("/api/admin/mata-kuliah", json=payload, headers=admin)
    assert duplikat.status_code == 409

    ubah_payload = {**payload, "nama": "Mata Kuliah Uji Ubah", "kapasitas": 12}
    ubah = client.put(
        "/api/admin/mata-kuliah/TEST-01", json=ubah_payload, headers=admin
    )
    assert ubah.status_code == 200
    katalog = client.get("/api/mata-kuliah").json()
    kelas = next(k for k in katalog if k["id_kelas"] == "TEST-01")
    assert kelas["nama"] == "Mata Kuliah Uji Ubah"
    assert kelas["kapasitas"] == 12

    hapus = client.delete("/api/admin/mata-kuliah/TEST-01", headers=admin)
    assert hapus.status_code == 200
    assert all(
        k["id_kelas"] != "TEST-01" for k in client.get("/api/mata-kuliah").json()
    )

    assert (
        client.post(
            "/api/krs/isi",
            json={"nim": "2310512001", "id_kelas": "IF602-A"},
            headers=mhs,
        ).status_code
        == 201
    )
    hapus_terpakai = client.delete("/api/admin/mata-kuliah/IF602-A", headers=admin)
    assert hapus_terpakai.status_code == 409
    assert any(
        k["id_kelas"] == "IF602-A" for k in client.get("/api/mata-kuliah").json()
    )
