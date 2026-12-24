"""Modul Kuota/Pendaftaran. Hanya nama di bawah ini yang boleh dipakai modul lain."""
from .service import (
    GagalDaftar,
    ajukan_krs,
    ambil_kelas,
    batal_kelas,
    get_kelas_dengan_kuota,
    get_krs_mahasiswa,
    get_perwalian,
    validasi_krs,
)

__all__ = [
    "GagalDaftar",
    "ajukan_krs",
    "ambil_kelas",
    "batal_kelas",
    "get_kelas_dengan_kuota",
    "get_krs_mahasiswa",
    "get_perwalian",
    "validasi_krs",
]
