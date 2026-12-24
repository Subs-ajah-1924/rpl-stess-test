"""Modul Mahasiswa. Hanya fungsi di bawah ini yang boleh dipakai modul lain."""
from .service import cek_status_aktif, get_batas_sks, get_mahasiswa

__all__ = ["cek_status_aktif", "get_batas_sks", "get_mahasiswa"]
