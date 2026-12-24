# testing-rpl — Simulasi SIAKAD KRS (PoC)

Project ini adalah versi deploy-ready dari web simulasi KRS untuk tugas Sumatif RPL.
Stack final: **FastAPI + PostgreSQL + Caddy + systemd + vanilla HTML/CSS/JS**.
Tidak memakai Docker, Redis, Node.js, atau Grafana di VM 1 GB RAM.

## Status setup

- [x] Struktur project baru di `testing-rpl/`
- [x] Dependency Python terpasang di `.venv/`
- [x] Backend FastAPI existing + perbaikan bug export dan asset static
- [x] Frontend static `siakad-krs` sudah terhubung secara file serving
- [x] Config environment, koneksi SQLAlchemy/psycopg, dan Alembic migration siap
- [x] Template deploy: Caddyfile, systemd service, tuning PostgreSQL, script setup Ubuntu
- [x] Tes regresi API/web
- [x] Migrasi store in-memory ke PostgreSQL (models, Alembic, seed, transaksi atomik)
- [x] Frontend `localStorage` ke REST API + autentikasi JWT (role mahasiswa/dosen/admin)
- [x] Endpoint monolitik/modular, `/benchmark`, dataset benchmark terpisah
- [x] Skrip k6 perbandingan dengan metrik per variant
- [ ] Uji beban target VM belum dijalankan; hasil aktual perlu direkam dari mesin eksternal

## Struktur

```text
testing-rpl/
├── backend/
│   ├── auth/ mahasiswa/ mata_kuliah/ pendaftaran/
│   ├── main.py              # FastAPI app
│   ├── config.py            # pydantic-settings (.env)
│   ├── db.py                # SQLAlchemy engine/session + db_ping
│   ├── models.py            # User, Mahasiswa, Kelas, KRSStatus, KRSItem
│   ├── seed.py              # seed akun & kelas awal (idempoten)
│   ├── alembic.ini
│   ├── alembic/             # migration schema PostgreSQL
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── benchmark/service.py # workload modular pembanding
│   └── tests/test_api.py, test_db.py, test_benchmark.py
├── frontend/siakad-krs/     # static web simulasi + benchmark.html
├── deploy/
│   ├── Caddyfile
│   ├── siakad-api.service
│   ├── postgresql-tuning.conf
│   └── setup-ubuntu.sh
├── scripts/
│   ├── load_test.js         # k6 KRS lama; perlu token sebelum dipakai
│   ├── benchmark_compare.js # k6 perbandingan monolitik/modular
│   └── stress_test.py       # stress test Python
├── docs/                    # diagram, arsitektur, laporan yang ada
├── .env.example
└── README.md
```

## Development lokal

Jalankan dari root `testing-rpl`:

```bash
python3 -m venv .venv
source .venv/bin/activate      # fish: source .venv/bin/activate.fish
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
```

Jalankan PostgreSQL lokal. Contoh cepat dengan Podman (port 55432, tidak bentrok dengan Postgres host):

```bash
podman run -d --name testing-rpl-pg \
  -e POSTGRES_USER=siakad -e POSTGRES_PASSWORD=siakad -e POSTGRES_DB=siakad_test \
  -p 55432:5432 docker.io/library/postgres:16-alpine
```

Buat database aplikasi, lalu isi `.env`:

```bash
podman exec testing-rpl-pg psql -U siakad -d postgres -c "CREATE DATABASE siakad OWNER siakad;"
cp .env.example .env
# DATABASE_URL=postgresql+psycopg://siakad:siakad@127.0.0.1:55432/siakad
```

Jalankan migration + seed dari `backend/`:

```bash
cd backend
../.venv/bin/alembic upgrade head
../.venv/bin/python seed.py
```

Jalankan server:

```bash
cd backend
../.venv/bin/python main.py
```

Atau memakai Uvicorn:

```bash
cd backend
../.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Buka:
- Web simulasi: `http://127.0.0.1:8000/`
- Swagger API: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

### Akun demo (hasil seed)

| Role | ID pengguna | Password |
|---|---|---|
| Mahasiswa | `2310512001` (Raka Pratama) | `mahasiswa123` |
| Mahasiswa | `2310512014` (Nadia Kusuma) | `mahasiswa123` |
| Mahasiswa | `2310512027` (Bagas Wicaksono) | `mahasiswa123` |
| Dosen wali | `dosen` | `dosen123` |
| Admin | `admin` | `admin123` |

### Autentikasi API

- `POST /api/auth/login` dengan `{"id_user","password"}` mengembalikan `access_token` JWT + profil `user`.
- Kirim header `Authorization: Bearer <token>` untuk endpoint terproteksi.
- `GET /api/mata-kuliah` publik.
- `POST /api/krs/isi`, `DELETE /api/krs/batal`, `POST /api/krs/ajukan` hanya mahasiswa pemilik NIM.
- `GET /api/krs/cetak/{nim}` boleh mahasiswa pemilik, dosen wali, atau admin.
- `POST /api/krs/validasi` dan `GET /api/validasi/mahasiswa` hanya dosen wali.
- `POST/PUT/DELETE /api/admin/mata-kuliah` hanya admin.
- Alur status KRS: `draf` → `diajukan` → `disetujui` atau `revisi` → `diajukan` lagi.
- Frontend menyimpan **hanya token JWT** di `localStorage`; seluruh data akademik diambil dari API.

Jalankan tes:

```bash
cd backend
# Default: SQLite sementara untuk tes cepat
../.venv/bin/pytest -q tests/

# Uji penuh termasuk race condition memakai PostgreSQL
TEST_DATABASE_URL='postgresql+psycopg://siakad:siakad@127.0.0.1:55432/siakad_test' \
  ../.venv/bin/pytest -q tests/
```

Catatan: backend memakai PostgreSQL. `ambil_kelas` mengunci baris kelas (`SELECT ... FOR UPDATE`) lalu menjalankan `UPDATE kelas SET terisi = terisi + 1 WHERE terisi < kapasitas` dan unique constraint `(nim, id_kelas)` untuk mencegah kuota jebol saat request paralel. `threading.Lock` sudah tidak dipakai.

## Deploy ke VM Ubuntu 1 GB / 2 vCPU

Asumsi project berada di `/opt/testing-rpl`. Deploy dari Git agar virtualenv Windows/Fedora lokal tidak ikut tersalin; script Ubuntu membuat `.venv` native untuk server.

```bash
sudo git clone https://github.com/Subs-ajah-1924/rpl-stess-test.git /opt/testing-rpl
cd /opt/testing-rpl
sudo bash deploy/setup-ubuntu.sh
```

Jangan salin folder `.venv` dari Windows/Linux desktop ke Ubuntu. Virtualenv berisi executable dan path khusus OS; deploy script membuat ulang virtualenv di VM.

Script tersebut:
- install Python, PostgreSQL, Caddy;
- membuat swap 2 GB jika belum ada;
- membuat `.venv` dan meng-install dependency;
- membuat user system `siakad` dan memberi ownership ke `/opt/testing-rpl`;
- mengaktifkan PostgreSQL.

### 1. Konfigurasi environment

```bash
sudo cp .env.example .env
sudo nano .env
sudo chown siakad:siakad .env
sudo chmod 600 .env
```

Isi minimal:
```env
ENVIRONMENT=production
DATABASE_URL=postgresql+psycopg://siakad:PASSWORD_DB@127.0.0.1:5432/siakad
JWT_SECRET=HASIL_OPENSSL_RAND_HEX_32
ALLOWED_ORIGINS=https://domainkamu.com
BENCHMARK_ENABLED=false
```

Buat secret dengan `openssl rand -hex 32`. Ganti password DB contoh. Jangan commit `.env` atau biarkan akun demo aktif untuk layanan publik.

### 2. Buat database dan user

```bash
sudo -u postgres psql -c "CREATE USER siakad WITH PASSWORD 'PASSWORD_DB';"
sudo -u postgres psql -c "CREATE DATABASE siakad OWNER siakad;"
```

### 3. Tuning PostgreSQL

Tambahkan isi `deploy/postgresql-tuning.conf` ke file konfigurasi PostgreSQL:

```bash
sudo sh -c 'cat deploy/postgresql-tuning.conf >> /etc/postgresql/16/main/postgresql.conf'
sudo systemctl restart postgresql
```

Sesuaikan `16` dengan versi PostgreSQL yang terpasang.

### 4. Migration dan seed database

```bash
cd /opt/testing-rpl/backend
sudo -u siakad /opt/testing-rpl/.venv/bin/alembic upgrade head
sudo -u siakad /opt/testing-rpl/.venv/bin/python seed.py
```

Alembic dan seed membaca `/opt/testing-rpl/.env` langsung. Hindari `env $(... | xargs)`: nilai seperti `APP_NAME` mengandung spasi.

Seed membuat 5 akun demo (`admin/admin123`, `dosen/dosen123`, tiga mahasiswa dengan password `mahasiswa123`: `2310512001`, `2310512014`, `2310512027`) dan 10 kelas semester 6 (`IF601-A` s.d. `UM601-A`).

### 5. Pasang service FastAPI

```bash
sudo cp deploy/siakad-api.service /etc/systemd/system/siakad-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now siakad-api
sudo systemctl status siakad-api
```

Cek health:
```bash
curl http://127.0.0.1:8000/health
```

### 6. Pasang Caddy

`deploy/Caddyfile` sudah memakai `test-rpl-pateguh.indonesiacentral.cloudapp.azure.com`. Jika DNS label berubah, perbarui hostname di file itu. Caddy melayani `/benchmark` sebagai static `benchmark.html`; API tetap diproxy ke Uvicorn.

```bash
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

Pastikan DNS domain mengarah ke IP VM dan firewall membuka port 80/443/22.

Verifikasi setelah service aktif:

```bash
curl -f https://domainkamu.com/health
curl -fI https://domainkamu.com/
curl -fI https://domainkamu.com/benchmark
```

Benchmark harus tetap mati di VM publik (`BENCHMARK_ENABLED=false`). Halaman static boleh dibuka, tetapi endpoint benchmark harus membalas 404 sampai diaktifkan sengaja pada environment terisolasi.

### 7. Firewall dan swap

```bash
sudo ufw allow 22
sudo ufw allow 80
sudo ufw allow 443
sudo ufw enable
swapon --show
free -m
```

## Perbandingan monolitik vs modular

`/benchmark` menjalankan pasangan request berurutan dan mengubah urutan tiap pasangan. Hasil browser hanya **median client latency + jumlah berhasil/error**; browser bukan alat load test.

Endpoint benchmark mati secara default. Aktifkan hanya pada database/environment terisolasi untuk sesi benchmark:

```env
BENCHMARK_ENABLED=true
```

Restart aplikasi setelah mengubah environment. Endpoint ini tidak memakai JWT karena gate eksplisit benchmark-only; **jangan aktifkan pada instance publik/produksi**. Sesudah uji, set kembali `BENCHMARK_ENABLED=false` lalu restart service.

Endpoint menerima `{"iterations": N}` dengan batas `1..1000`:
- `POST /api/benchmark/monolithic`
- `POST /api/benchmark/modular`

Kedua endpoint membaca dataset yang sama dan melakukan algoritme yang sama; result count/checksum harus sama. Mereka tidak mengubah tabel KRS/kelas. Selisih hasil ukur hanya menggambarkan overhead dua struktur implementasi pada workload ini—bukan klaim modularitas umumnya mempercepat aplikasi. Cold start, cache, koneksi, dan noise OS bisa memengaruhi hasil; jalankan beberapa kali.

### k6 dari host eksternal

Pastikan API benchmark aktif dan bisa dijangkau dari laptop/mesin load generator. Mulai kecil, lalu tingkatkan rate setelah resource VM terpantau:

```bash
mkdir -p reports
BASE_URL=https://siakad.domainkamu.com \
ENVIRONMENT=vm-1gb-2cpu \
COMMIT=working-tree \
WORKERS=1 \
DB_CONFIG='PostgreSQL local, shared_buffers=128MB, max_connections=20' \
BENCH_ITERATIONS=100 \
DURATION=10s RATE=5 VUS=5 \
k6 run --summary-export=reports/benchmark-summary-k6.json \
  scripts/benchmark_compare.js
```

k6 menjalankan rate yang sama **per endpoint** (`RATE=5` berarti target kedatangan kedua scenario sekitar 10 request/detik total). Metrik `http_req_duration` ditag `variant`; summary juga berisi `monolithic_error_rate`, `modular_error_rate`, count, dan metadata environment. Output lengkap tersimpan di `benchmark-summary.json` karena `handleSummary`; k6 juga menulis summary ke stdout. Simpan kedua file dengan catatan CPU/RAM dan tanggal. Jangan menganggap threshold pass sebagai klaim hasil produksi.

Variabel: `BASE_URL`, `BENCH_ITERATIONS`, `DURATION`, `RATE`, `VUS`, `MAX_VUS`, `ENVIRONMENT`, `COMMIT`, `WORKERS`, `DB_CONFIG`. `BENCHMARK_TOKEN` opsional untuk deployment yang menambah lapisan auth di proxy.

## Stress test

- Jalankan k6 dari laptop/CI, bukan dari VM.
- Script saat ini: `scripts/load_test.js`; **belum memakai login JWT** — perlu disesuaikan sebelum benchmark karena endpoint KRS kini terproteksi.
- Rencana target: 500 RPS, latency p95 ≤ 2 detik, skenario race condition kuota kelas.
- Simpan output JSON k6 sebagai bukti laporan M5.

## Catatan penting

- Jangan jalankan lebih dari 1 worker Uvicorn dulu di 1 GB RAM. Naik ke 2 worker hanya jika `free -m` menyisakan >250 MB.
- Ganti `JWT_SECRET` produksi dengan string acak ≥32 byte, misal `openssl rand -hex 32`.
- Jangan buka port 5432 ke publik.
- Simpan `.env` dan secret hanya di server, jangan commit ke Git.
