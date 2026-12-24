"""Modul Mata Kuliah. Hanya fungsi di bawah ini yang boleh dipakai modul lain."""
from .service import (
    GagalKelas,
    cek_bentrok,
    get_daftar_kelas,
    get_kelas,
    hapus_kelas,
    kelas_to_dict,
    tambah_kelas,
    update_kelas,
)

__all__ = [
    "GagalKelas",
    "cek_bentrok",
    "get_daftar_kelas",
    "get_kelas",
    "hapus_kelas",
    "kelas_to_dict",
    "tambah_kelas",
    "update_kelas",
]
