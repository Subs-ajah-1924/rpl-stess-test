"""Dependency FastAPI untuk autentikasi JWT dan otorisasi role."""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .service import decode_access_token, get_profile

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Token autentikasi diperlukan")
    payload = decode_access_token(credentials.credentials)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")
    user = get_profile(payload["sub"])
    if user is None:
        raise HTTPException(status_code=401, detail="Pengguna tidak ditemukan")
    return user


def require_role(*roles: str):
    def checker(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="Akses ditolak untuk role ini")
        return user

    return checker
