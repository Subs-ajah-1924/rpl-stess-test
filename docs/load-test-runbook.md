# Runbook Uji Beban SIAKAD

Semua load dijalankan dari Fedora. Runbook pakai Fish. Mulai monitor VM lewat SSH sebelum run. Domain target sudah diisi eksplisit; jangan ganti menjadi localhost.

## Rate test read-only: 100, 250, 500 HTTP RPS

Script hanya GET `/`, `/api/mata-kuliah`, dan `/health`, membagi total rate rata ke tiga endpoint. Tiap rate punya durasi 30 detik. Jalankan berurutan, baca hasil JSON dan kondisi VM sesudah setiap tahap. Jangan lanjut jika threshold silang, error ≥1%, p95 >2 detik, dropped iteration >0, atau service/RAM/swap tidak stabil.

Dari root repo di Fish:

```fish
mkdir -p reports
set RUN_ID (date -u +%Y%m%dT%H%M%SZ)

env \
  BASE_URL=https://test-rpl-pateguh.indonesiacentral.cloudapp.azure.com \
  TEST_MODE=rate TARGET_RPS=100 DURATION=30s MAX_VUS=1000 \
  OUTPUT_JSON="reports/rate-100-$RUN_ID.json" \
  ENVIRONMENT=azure-vm COMMIT=manual-run \
  VM_SIZE='Standard B2ats v2, 2 vCPU, 1 GiB RAM' WORKERS=1 \
  DB_CONFIG='PostgreSQL local; see deploy/postgresql-tuning.conf' \
  k6 run scripts/load_test_readonly.js
```

Jika 100 RPS aman dan lolos, buat ID baru lalu jalankan 250 RPS:

```fish
set RUN_ID (date -u +%Y%m%dT%H%M%SZ)
env \
  BASE_URL=https://test-rpl-pateguh.indonesiacentral.cloudapp.azure.com \
  TEST_MODE=rate TARGET_RPS=250 DURATION=30s MAX_VUS=1000 \
  OUTPUT_JSON="reports/rate-250-$RUN_ID.json" \
  ENVIRONMENT=azure-vm COMMIT=manual-run \
  VM_SIZE='Standard B2ats v2, 2 vCPU, 1 GiB RAM' WORKERS=1 \
  DB_CONFIG='PostgreSQL local; see deploy/postgresql-tuning.conf' \
  k6 run scripts/load_test_readonly.js
```

Jika 250 RPS aman dan lolos, buat ID baru lalu jalankan 500 RPS:

```fish
set RUN_ID (date -u +%Y%m%dT%H%M%SZ)
env \
  BASE_URL=https://test-rpl-pateguh.indonesiacentral.cloudapp.azure.com \
  TEST_MODE=rate TARGET_RPS=500 DURATION=30s MAX_VUS=1000 \
  OUTPUT_JSON="reports/rate-500-$RUN_ID.json" \
  ENVIRONMENT=azure-vm COMMIT=manual-run \
  VM_SIZE='Standard B2ats v2, 2 vCPU, 1 GiB RAM' WORKERS=1 \
  DB_CONFIG='PostgreSQL local; see deploy/postgresql-tuning.conf' \
  k6 run scripts/load_test_readonly.js
```

Pastikan target dan angka summary sesuai:

```fish
jq '{base_url: .metadata.base_url, mode: .metadata.test_mode, target_rps: .metadata.target_rps, summary: .summary, per_endpoint: .metrics.per_endpoint}' reports/rate-100-$RUN_ID.json
```

## Simulasi 1.000 VU read-only

Ini run terpisah dari tes rate. Tiap VU mengirim satu GET per iterasi, berpindah endpoint, lalu menunggu satu detik. RPS aktual dapat berbeda dari 1.000; catat angka aktual, p95, error, dan dropped iterations. Kapasitas VM kecil; run tetap bisa membuat layanan tidak tersedia.

```fish
set RUN_ID (date -u +%Y%m%dT%H%M%SZ)
env \
  BASE_URL=https://test-rpl-pateguh.indonesiacentral.cloudapp.azure.com \
  TEST_MODE=vus VUS=1000 DURATION=30s \
  OUTPUT_JSON="reports/vus-1000-$RUN_ID.json" \
  ENVIRONMENT=azure-vm COMMIT=manual-run \
  VM_SIZE='Standard B2ats v2, 2 vCPU, 1 GiB RAM' WORKERS=1 \
  DB_CONFIG='PostgreSQL local; see deploy/postgresql-tuning.conf' \
  k6 run scripts/load_test_readonly.js
```

## Pantau VM lewat SSH

SSH ke VM, lalu buka terminal terpisah sebelum mulai load:

```bash
top
watch -n 2 'free -h; echo; swapon --show'
vmstat 1
systemctl show siakad-api -p ActiveState -p NRestarts -p MemoryCurrent
sudo journalctl -u siakad-api -f
sudo journalctl -u caddy -f
sudo journalctl -u postgresql -f
df -h /
sudo -u postgres psql -d siakad -c \
  "SELECT state, count(*) FROM pg_stat_activity WHERE datname = current_database() GROUP BY state ORDER BY state;"
```

Stop k6 dengan `Ctrl-C` jika error bertambah, p95 terus di atas 2 detik, available RAM hampir habis, swap in/out terus aktif, log menunjukkan OOM, service restart, disk menipis, atau SSH/load generator tidak responsif. Simpan JSON dan catat waktu serta snapshot resource. VM mungkin down; tunggu service pulih sebelum run lain.

## Siapkan data disposable untuk race condition KRS

Jangan jalankan race bersamaan dengan rate/VU test. Script membuat akun mahasiswa baru dan satu kelas kapasitas 1; tidak memakai akun seed atau kelas aktif. Contoh gunakan 32 mahasiswa dan ID baru tiap run.

Di VM, masuk sebagai SSH user lalu jalankan Bash command berikut. `.env` dibaca di dalam proses, tidak dicetak:

```bash
RUN_ID=race$(date -u +%y%m%d)
CREDENTIALS=/opt/testing-rpl/private/race-users-${RUN_ID}.json
sudo install -d -o siakad -g siakad -m 700 /opt/testing-rpl/private
sudo -u siakad bash -c \
  'set -a; . /opt/testing-rpl/.env; set +a; exec /opt/testing-rpl/.venv/bin/python /opt/testing-rpl/scripts/race_data.py create --run-id "$1" --students 32 --credentials-file "$2"' \
  bash "$RUN_ID" "$CREDENTIALS"
sudo -u siakad bash -c \
  'set -a; . /opt/testing-rpl/.env; set +a; exec /opt/testing-rpl/.venv/bin/python /opt/testing-rpl/scripts/race_data.py inspect --run-id "$1"' \
  bash "$RUN_ID"
```

`RUN_ID` harus lowercase alphanumeric, 4–12 karakter, dan unik. Simpan nilainya untuk cleanup. Jika create berhenti atau gagal, jalankan `inspect`; gunakan `cleanup --run-id ... --credentials-file ...` untuk menghapus data disposable dan file credential final/pending milik run itu saja.

Salin credential ke Fedora lewat SSH tanpa mencetak isinya. Ganti `SSH_USER` dan `VM_HOST`:

```fish
mkdir -p reports ~/.local/share/siakad-load-test
chmod 700 ~/.local/share/siakad-load-test
set RUN_ID raceYYMMDD
set REMOTE_CREDENTIALS "/opt/testing-rpl/private/race-users-$RUN_ID.json"
set REMOTE_COPY "/home/SSH_USER/.local/share/siakad-load-test/race-users-$RUN_ID.json"
ssh SSH_USER@VM_HOST "sudo install -o SSH_USER -g SSH_USER -m 600 '$REMOTE_CREDENTIALS' '$REMOTE_COPY'"
scp "SSH_USER@VM_HOST:$REMOTE_COPY" "reports/race-users-$RUN_ID.json"
chmod 600 "reports/race-users-$RUN_ID.json"
```

Jangan `cat` atau commit file credential. `RACE_USERS_FILE` menunjuk file lokal ini saat k6 dijalankan; output summary tidak menyimpan password atau JWT. Hapus salinan Fedora sesudah test dan cleanup.

## Jalankan race condition

Race script memakai barrier lokal Fedora agar semua VU siap sebelum POST dan selesai POST sebelum satu VU verifikasi API. Jalankan ini di terminal Fedora pertama, lalu biarkan hidup saat test berjalan. Token dibuat sekali, disimpan lokal mode 0600, dan dimuat juga pada terminal kedua:

```fish
set RUN_ID raceYYMMDD
set BARRIER_TOKEN_FILE "reports/race-barrier-$RUN_ID.token"
umask 077
openssl rand -hex 32 > "$BARRIER_TOKEN_FILE"
chmod 600 "$BARRIER_TOKEN_FILE"
set -x RACE_BARRIER_TOKEN (string trim < "$BARRIER_TOKEN_FILE")
set -x RACE_BARRIER_PORT 18765
set -x RACE_BARRIER_PARTICIPANTS 32
set -x RACE_BARRIER_RUN_ID "$RUN_ID"
node scripts/race_barrier_server.js
```

Lulus bila tepat satu request mendapat 201, 31 request lain mendapat 409, `krs_item_count=1`, dan `terisi=1` pada `kapasitas=1`. Script memverifikasi item KRS setiap mahasiswa dan kuota via API sebelum menandai `race_check_passed=true`; SQL inspect tetap jadi cross-check independen. Hasil lain berarti race check gagal; simpan output sebelum cleanup.

```fish
set RUN_ID raceYYMMDD
set RACE_USERS_FILE "reports/race-users-$RUN_ID.json"
set -x RACE_BARRIER_TOKEN (string trim < "reports/race-barrier-$RUN_ID.token")
set -x RACE_BARRIER_PORT 18765
set -x RACE_BARRIER_PARTICIPANTS 32
set -x RACE_BARRIER_RUN_ID "$RUN_ID"
set -x RACE_BARRIER_URL "http://127.0.0.1:$RACE_BARRIER_PORT/wait"
env \
  BASE_URL=https://test-rpl-pateguh.indonesiacentral.cloudapp.azure.com \
  RACE_USERS_FILE="$RACE_USERS_FILE" \
  RACE_CLASS_ID="kt$RUN_ID" \
  RACE_RUN_ID="$RACE_BARRIER_RUN_ID" \
  RACE_BARRIER_URL="$RACE_BARRIER_URL" \
  RACE_BARRIER_TOKEN="$RACE_BARRIER_TOKEN" \
  OUTPUT_JSON="reports/race-$RUN_ID.json" \
  ENVIRONMENT=azure-vm COMMIT=manual-run \
  VM_SIZE='Standard B2ats v2, 2 vCPU, 1 GiB RAM' WORKERS=1 \
  k6 run scripts/krs_race_test.js
```

Di VM, verifikasi `inspect` lagi, lalu cleanup data tepat untuk ID run yang sama:

```bash
sudo -u siakad bash -c \
  'set -a; . /opt/testing-rpl/.env; set +a; exec /opt/testing-rpl/.venv/bin/python /opt/testing-rpl/scripts/race_data.py inspect --run-id "$1"' \
  bash raceYYMMDD
sudo -u siakad bash -c \
  'set -a; . /opt/testing-rpl/.env; set +a; exec /opt/testing-rpl/.venv/bin/python /opt/testing-rpl/scripts/race_data.py cleanup --run-id "$1" --credentials-file "$2"' \
  bash raceYYMMDD "/opt/testing-rpl/private/race-users-raceYYMMDD.json"
rm -f "reports/race-users-raceYYMMDD.json" "reports/race-barrier-raceYYMMDD.token"
ssh SSH_USER@VM_HOST "rm -f '$REMOTE_COPY'"
```

Ganti `raceYYMMDD` dengan ID yang dibuat. Jangan ulangi test dengan credential sama; buat run ID baru. Jangan truncate/reset database.

## Batas klaim

Target 100/250/500 RPS dan 1.000 VU hanya membuktikan workload GET pada satu instance VM ini. Deployment saat ini satu Uvicorn worker, 2 vCPU, 1 GiB RAM; ini tidak menguji variasi 1/2/4 instance. Race test membuktikan kuota pada satu skenario kelas kapasitas 1, bukan generalisasi semua transaksi KRS.
