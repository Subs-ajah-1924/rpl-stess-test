"""Model SQLAlchemy untuk SIAKAD KRS PoC."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    nama: Mapped[str] = mapped_column(String(120), nullable=False)


class Mahasiswa(Base):
    __tablename__ = "mahasiswa"

    nim: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    ips: Mapped[float] = mapped_column(Float, nullable=False)
    ipk: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    prodi: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    semester: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    aktif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    dosen_wali_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class Kelas(Base):
    __tablename__ = "kelas"
    __table_args__ = (
        CheckConstraint("sks > 0", name="ck_kelas_sks_positif"),
        CheckConstraint("kapasitas > 0", name="ck_kelas_kapasitas_positif"),
        CheckConstraint("terisi >= 0 AND terisi <= kapasitas", name="ck_kelas_kuota"),
    )

    id_kelas: Mapped[str] = mapped_column(String(32), primary_key=True)
    kode: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    kelas: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    nama: Mapped[str] = mapped_column(String(120), nullable=False)
    sks: Mapped[int] = mapped_column(Integer, nullable=False)
    smt: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    kapasitas: Mapped[int] = mapped_column(Integer, nullable=False)
    terisi: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    hari: Mapped[str] = mapped_column(String(20), nullable=False)
    mulai: Mapped[int] = mapped_column(Integer, nullable=False)
    selesai: Mapped[int] = mapped_column(Integer, nullable=False)
    ruang: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    dosen: Mapped[str] = mapped_column(String(120), nullable=False, default="")


class KRSStatus(Base):
    __tablename__ = "krs_status"

    nim: Mapped[str] = mapped_column(
        String(32), ForeignKey("mahasiswa.nim", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draf")
    catatan: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tanggal: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class KRSItem(Base):
    __tablename__ = "krs_item"
    __table_args__ = (
        UniqueConstraint("nim", "id_kelas", name="uq_krs_item_nim_kelas"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nim: Mapped[str] = mapped_column(
        String(32), ForeignKey("mahasiswa.nim", ondelete="CASCADE"), nullable=False, index=True
    )
    id_kelas: Mapped[str] = mapped_column(
        String(32), ForeignKey("kelas.id_kelas", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class BenchmarkRecord(Base):
    """Isolated, deterministic read-only rows for endpoint comparison."""

    __tablename__ = "benchmark_record"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payload: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    weight: Mapped[int] = mapped_column(Integer, nullable=False)
