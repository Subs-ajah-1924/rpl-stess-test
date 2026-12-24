"""Modul autentikasi: verifikasi password dan JWT."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from config import settings
from db import SessionLocal
from models import Mahasiswa, User


def login(id_user: str, password: str) -> dict | None:
    with SessionLocal() as session:
        user = session.get(User, id_user)
        if user is None:
            return None
        try:
            valid = bcrypt.checkpw(password.encode(), user.password_hash.encode())
        except ValueError:
            valid = False
        if not valid:
            return None
        return {"id": user.id, "role": user.role, "nama": user.nama}


def create_access_token(user_id: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    return jwt.encode(
        {"sub": user_id, "role": role, "exp": expire},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.InvalidTokenError:
        return None


def get_profile(user_id: str) -> dict | None:
    with SessionLocal() as session:
        user = session.get(User, user_id)
        if user is None:
            return None
        profile: dict = {
            "id": user.id,
            "role": user.role,
            "nama": user.nama,
            "username": user.id,
        }
        if user.role == "mahasiswa":
            mhs = session.get(Mahasiswa, user.id)
            if mhs is not None:
                profile.update(
                    nim=mhs.nim,
                    prodi=mhs.prodi,
                    semester=mhs.semester,
                    ips=mhs.ips,
                    ipk=mhs.ipk,
                )
                if mhs.dosen_wali_id:
                    dosen = session.get(User, mhs.dosen_wali_id)
                    profile["dosen_wali"] = {
                        "id": mhs.dosen_wali_id,
                        "nama": dosen.nama if dosen else "",
                    }
        return profile
