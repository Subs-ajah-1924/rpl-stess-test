#!/usr/bin/env bash
# Bootstrap dependency untuk Ubuntu Server 22.04/24.04 (VM 1 GB RAM / 2 vCPU).
# Jalankan dari root: sudo bash deploy/setup-ubuntu.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Jalankan dengan sudo: sudo bash deploy/setup-ubuntu.sh" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${APP_DIR:-$(cd "${SCRIPT_DIR}/.." && pwd)}"

echo "[1/5] Install package sistem..."
apt-get update
apt-get install -y --no-install-recommends \
  python3 python3-venv python3-pip \
  postgresql postgresql-contrib \
  caddy curl git ca-certificates

echo "[2/5] Siapkan swap jika belum ada..."
if ! swapon --show | grep -q .; then
  if [[ ! -f /swapfile ]]; then
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
  fi
  swapon /swapfile
  if ! grep -q '^/swapfile ' /etc/fstab; then
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
  fi
fi

echo "[3/5] Buat virtualenv dan install dependency Python..."
python3 -m venv "${APP_DIR}/.venv"
"${APP_DIR}/.venv/bin/python" -m pip install --upgrade pip
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/backend/requirements.txt"

echo "[4/5] Aktifkan PostgreSQL dan siapkan user service..."
systemctl enable --now postgresql
if ! id -u siakad >/dev/null 2>&1; then
  useradd --system --home-dir "${APP_DIR}" --shell /usr/sbin/nologin siakad
fi
chown -R siakad:siakad "${APP_DIR}"

echo "[5/5] Setup dasar selesai."
cat <<EOF

Langkah manual berikutnya:
1. Copy .env:        cp ${APP_DIR}/.env.example ${APP_DIR}/.env
   Set ownership:   chown siakad:siakad ${APP_DIR}/.env
   Lindungi secrets: chmod 600 ${APP_DIR}/.env
2. Edit ${APP_DIR}/.env (DATABASE_URL, JWT_SECRET); buat secret dengan: openssl rand -hex 32
3. Buat database/user PostgreSQL:
   sudo -u postgres psql -c "CREATE USER siakad WITH PASSWORD 'GANTI_PASSWORD';"
   sudo -u postgres psql -c "CREATE DATABASE siakad OWNER siakad;"
4. Terapkan tuning:  deploy/postgresql-tuning.conf ke postgresql.conf lalu:
   sudo systemctl restart postgresql
5. Migration + seed (tanpa env/xargs):
   cd ${APP_DIR}/backend
   sudo -u siakad ${APP_DIR}/.venv/bin/alembic upgrade head
   sudo -u siakad ${APP_DIR}/.venv/bin/python seed.py
6. Pasang service:   deploy/siakad-api.service -> /etc/systemd/system/siakad-api.service
   sudo systemctl daemon-reload && sudo systemctl enable --now siakad-api
7. Pasang Caddy:     deploy/Caddyfile -> /etc/caddy/Caddyfile
   Periksa host domain di deploy/Caddyfile.
   sudo systemctl reload caddy
8. Cek:              curl http://127.0.0.1:8000/health
EOF
