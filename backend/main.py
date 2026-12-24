from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import os
from time import perf_counter

from sqlalchemy import select

import auth
import pendaftaran
import mahasiswa
import mata_kuliah
import benchmark
from config import settings
from db import db_ping, SessionLocal
from models import BenchmarkRecord

app = FastAPI(
    title="Simulasi Sistem KRS - PoC",
    description="Implementasi Skema 2 untuk Proyek Sumatif RPL. Fokus: Stress Testing & Modularitas.",
    version="2.0.0"
)

# Mount static frontend from frontend/siakad-krs
frontend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "siakad-krs"))
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")
    for folder in ("css", "js", "assets"):
        folder_path = os.path.join(frontend_path, folder)
        if os.path.isdir(folder_path):
            app.mount(f"/{folder}", StaticFiles(directory=folder_path), name=folder)

@app.get("/", include_in_schema=False)
def serve_frontend():
    if os.path.exists(os.path.join(frontend_path, "index.html")):
        return FileResponse(os.path.join(frontend_path, "index.html"))
    return {"message": "SIAKAD Backend API running. Docs at /docs"}

@app.get("/benchmark", include_in_schema=False)
def serve_benchmark_page():
    return FileResponse(os.path.join(frontend_path, "benchmark.html"))

@app.get("/health")
def health():
    db_ok = db_ping()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unreachable",
    }

# --- MODELS ---

class LoginRequest(BaseModel):
    id_user: str
    password: str

class PermintaanKRS(BaseModel):
    nim: str
    id_kelas: str

class AjukanKRSRequest(BaseModel):
    nim: str

class ValidasiKRSRequest(BaseModel):
    nim: str
    status: bool
    catatan: str = ""

class MataKuliahRequest(BaseModel):
    id_kelas: str
    nama: str
    sks: int
    kapasitas: int
    hari: str
    mulai: int
    selesai: int
    kode: str = ""
    kelas: str = ""
    smt: int = 6
    ruang: str = ""
    dosen: str = ""

class BenchmarkRequest(BaseModel):
    iterations: int = Field(ge=1, le=1000)

# --- OTORISASI ---

def _pastikan_diri_sendiri(user: dict, nim: str) -> None:
    if user["id"] != nim:
        raise HTTPException(status_code=403, detail="Akses ditolak untuk data mahasiswa ini")

def _pastikan_boleh_lihat(user: dict, nim: str) -> None:
    if user["role"] == "admin" or user["id"] == nim:
        return
    if user["role"] == "dosen":
        mhs = mahasiswa.get_mahasiswa(nim)
        if mhs is not None and mhs["dosen_wali_id"] == user["id"]:
            return
    raise HTTPException(status_code=403, detail="Akses ditolak untuk data mahasiswa ini")

# --- ENDPOINTS ---

def _require_benchmark_enabled() -> None:
    if not settings.benchmark_enabled:
        raise HTTPException(status_code=404, detail="Benchmark tidak diaktifkan")

@app.post("/api/benchmark/monolithic")
def benchmark_monolithic(data: BenchmarkRequest):
    """Single-handler baseline; workload is read-only and bounded."""
    _require_benchmark_enabled()
    started = perf_counter()
    with SessionLocal() as session:
        records = session.execute(
            select(BenchmarkRecord.id, BenchmarkRecord.weight).order_by(
                BenchmarkRecord.id
            )
        ).all()
    checksum = 0
    for _ in range(data.iterations):
        for record in records:
            checksum += record.id * record.weight
    duration_ms = (perf_counter() - started) * 1000
    return {
        "variant": "monolithic",
        "iterations": data.iterations,
        "result_count": len(records),
        "checksum": checksum,
        "duration_ms": round(duration_ms, 3),
    }

@app.post("/api/benchmark/modular")
def benchmark_modular(data: BenchmarkRequest):
    """Same benchmark workload delegated to a modular service."""
    _require_benchmark_enabled()
    return benchmark.run_modular_benchmark(data.iterations)

@app.post("/api/auth/login")
def login(data: LoginRequest):
    user = auth.login(data.id_user, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="ID atau Password salah")
    profile = auth.get_profile(user["id"])
    token = auth.create_access_token(user["id"], user["role"])
    return {"access_token": token, "token_type": "bearer", "user": profile}

@app.get("/api/auth/me")
def me(user: dict = Depends(auth.get_current_user)):
    return {"user": user}

@app.get("/api/mata-kuliah")
def lihat_mata_kuliah():
    """Use Case: Lihat mata kuliah (Mahasiswa/Dosen/Admin)"""
    return pendaftaran.get_kelas_dengan_kuota()

@app.post("/api/krs/isi", status_code=201)
def isi_krs(
    data: PermintaanKRS,
    user: dict = Depends(auth.require_role("mahasiswa")),
):
    """Use Case: Isi KRS (Mahasiswa) - Target Stress Test 500 RPS"""
    _pastikan_diri_sendiri(user, data.nim)
    try:
        return pendaftaran.ambil_kelas(data.nim, data.id_kelas)
    except pendaftaran.GagalDaftar as e:
        raise HTTPException(status_code=e.kode, detail=e.pesan)

@app.delete("/api/krs/batal")
def batal_krs(
    nim: str,
    id_kelas: str,
    user: dict = Depends(auth.require_role("mahasiswa")),
):
    """Use Case: Ubah KRS (Mahasiswa)"""
    _pastikan_diri_sendiri(user, nim)
    try:
        pendaftaran.batal_kelas(nim, id_kelas)
        return {"status": "success", "message": f"Kelas {id_kelas} berhasil dihapus dari KRS"}
    except pendaftaran.GagalDaftar as e:
        raise HTTPException(status_code=e.kode, detail=e.pesan)

@app.post("/api/krs/ajukan")
def ajukan_krs(
    data: AjukanKRSRequest,
    user: dict = Depends(auth.require_role("mahasiswa")),
):
    """Use Case: Ajukan KRS ke dosen wali (Mahasiswa)"""
    _pastikan_diri_sendiri(user, data.nim)
    try:
        pendaftaran.ajukan_krs(data.nim)
        return {"status": "success", "message": "KRS diajukan ke dosen wali"}
    except pendaftaran.GagalDaftar as e:
        raise HTTPException(status_code=e.kode, detail=e.pesan)

@app.get("/api/krs/cetak/{nim}")
def cetak_krs(nim: str, user: dict = Depends(auth.get_current_user)):
    """Use Case: Cetak KRS (Mahasiswa/Dosen Wali/Admin)"""
    _pastikan_boleh_lihat(user, nim)
    return pendaftaran.get_krs_mahasiswa(nim)

@app.post("/api/krs/validasi")
def validasi_krs(
    data: ValidasiKRSRequest,
    user: dict = Depends(auth.require_role("dosen")),
):
    """Use Case: Validasi KRS (Dosen Wali)"""
    mhs = mahasiswa.get_mahasiswa(data.nim)
    if mhs is None:
        raise HTTPException(status_code=404, detail="Mahasiswa tidak ditemukan")
    if mhs["dosen_wali_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Bukan mahasiswa perwalian Anda")
    try:
        pendaftaran.validasi_krs(data.nim, data.status, data.catatan)
        pesan = (
            f"KRS {data.nim} berhasil divalidasi"
            if data.status
            else f"Permintaan revisi KRS {data.nim} dikirim"
        )
        return {"status": "success", "message": pesan}
    except pendaftaran.GagalDaftar as e:
        raise HTTPException(status_code=e.kode, detail=e.pesan)

@app.get("/api/validasi/mahasiswa")
def daftar_perwalian(user: dict = Depends(auth.require_role("dosen"))):
    """Use Case: Daftar mahasiswa perwalian untuk validasi (Dosen Wali)"""
    return pendaftaran.get_perwalian(user["id"])

@app.post("/api/admin/mata-kuliah")
def tambah_mata_kuliah(
    data: MataKuliahRequest,
    user: dict = Depends(auth.require_role("admin")),
):
    """Use Case: Kelola mata kuliah (Admin)"""
    try:
        mata_kuliah.tambah_kelas(
            data.id_kelas, data.nama, data.sks, data.kapasitas,
            data.hari, data.mulai, data.selesai,
            kode=data.kode, kelas=data.kelas, smt=data.smt,
            ruang=data.ruang, dosen=data.dosen,
        )
        return {"status": "success", "message": f"Mata kuliah {data.nama} berhasil ditambahkan"}
    except mata_kuliah.GagalKelas as e:
        raise HTTPException(status_code=e.kode, detail=e.pesan)

@app.put("/api/admin/mata-kuliah/{id_kelas}")
def ubah_mata_kuliah(
    id_kelas: str,
    data: MataKuliahRequest,
    user: dict = Depends(auth.require_role("admin")),
):
    """Use Case: Kelola mata kuliah (Admin)"""
    try:
        hasil = mata_kuliah.update_kelas(
            id_kelas, data.nama, data.sks, data.kapasitas,
            data.hari, data.mulai, data.selesai,
            kode=data.kode, kelas=data.kelas, smt=data.smt,
            ruang=data.ruang, dosen=data.dosen,
        )
        return {"status": "success", "message": f"Mata kuliah {data.nama} berhasil diubah", "kelas": hasil}
    except mata_kuliah.GagalKelas as e:
        raise HTTPException(status_code=e.kode, detail=e.pesan)

@app.delete("/api/admin/mata-kuliah/{id_kelas}")
def hapus_mata_kuliah(
    id_kelas: str,
    user: dict = Depends(auth.require_role("admin")),
):
    """Use Case: Kelola mata kuliah (Admin)"""
    try:
        mata_kuliah.hapus_kelas(id_kelas)
        return {"status": "success", "message": f"Mata kuliah {id_kelas} berhasil dihapus"}
    except mata_kuliah.GagalKelas as e:
        raise HTTPException(status_code=e.kode, detail=e.pesan)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
