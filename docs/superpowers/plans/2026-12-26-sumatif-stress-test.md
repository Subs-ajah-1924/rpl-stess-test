# Sumatif Stress Test Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Siapkan alat uji terukur untuk 100/250/500 HTTP RPS, 1.000 VU read-only, dan race condition KRS dengan data disposable pada VM publik yang sama.

**Architecture:** Pisahkan workload HTTP rate/VU dari race test agar metrik tidak tercampur. Provisioning dan cleanup data race dijalankan langsung di VM lewat SSH dan SQLAlchemy lokal, bukan endpoint administrasi publik; k6 menerima akun hanya melalui input lokal dan tidak menyimpan token/password ke summary.

**Tech Stack:** k6 JavaScript, Python/SQLAlchemy backend yang sudah ada, PostgreSQL pada VM, Fish runbook.

**Spec:** `docs/superpowers/specs/2026-12-26-sumatif-stress-test-design.md`

## Global Constraints

- Semua load dijalankan user dari Fedora; jangan kirim load publik dari sesi implementasi.
- Rate test hanya GET `/`, `/api/mata-kuliah`, `/health`; target total 100, 250, 500 HTTP RPS, 30 detik per run.
- VU test read-only 1.000 VU, 30 detik; VU bukan proksi RPS.
- Race test hanya `POST /api/krs/isi` dengan akun/kelas disposable, kelas kapasitas 1; ekspektasi tepat satu 201 dan lainnya 409.
- Threshold performa p95 ≤ 2.000 ms dan HTTP failure <1%; catat dropped iterations serta metrik per endpoint.
- Jangan truncate/reset DB, mengubah/menghapus seed data, mengekspos PostgreSQL, atau menyimpan JWT/password ke JSON.
- Deployment saat ini satu Uvicorn instance, 2 vCPU, 1 GiB RAM; jangan klaim variasi 1/2/4 instance.

## Review Focus

- Rate total harus terbagi rata dan menjumlah target (uji 100/250/500 RPS; task 1).
- VU 1.000 tidak boleh membuat spike sinkron yang tak terencana; cek jumlah VU dan metrik/dropped iterations (task 1).
- Run JSON harus tetap valid saat request gagal/threshold silang dan tidak membocorkan secret (task 1).
- Race setup/cleanup hanya menyentuh ID/prefix run spesifik, termasuk cleanup parsial (task 2).
- Race test harus memvalidasi status HTTP sekaligus nilai DB akhir, bukan sekadar request selesai (task 3).

---

### Task 1: HTTP rate and 1,000 VU workloads

**Files:**
- Modify: `scripts/load_test_readonly.js`
- Modify: `docs/load-test-runbook.md`
- Modify: `README.md`
- Test: `scripts/tests/load_test_readonly_smoke.sh` (local HTTP stub; no public traffic)

**Interfaces:**
- Consumes env `BASE_URL`, `TEST_MODE=rate|vus`, `TARGET_RPS`, `VUS`, `DURATION`, `OUTPUT_JSON`, `ENVIRONMENT`, `COMMIT`, `VM_SIZE`, `WORKERS`, `DB_CONFIG`.
- Produces timestamped JSON summary with base URL, mode/target/duration, overall and per-endpoint latency/failure metrics, actual HTTP RPS, checks, and dropped iterations. Never include auth secrets.
- Rate mode distributes `TARGET_RPS` evenly across the three GET endpoints using k6 arrival-rate executors; VU mode runs exactly `VUS` read-only virtual users for `DURATION`.

- [ ] **Step 1: Add stub assertions for rate and VU modes**

Assert a 30-second-equivalent short test reaches each endpoint, rate-mode requested total is split across endpoints, VU mode uses configured VU count, JSON has metadata/summary/per-endpoint metrics, and failing responses produce nonzero failure/check failure without invalid JSON.

- [ ] **Step 2: Run stub tests and confirm they fail**

Run: `bash scripts/tests/load_test_readonly_smoke.sh`
Expected: FAIL because new mode/target contract is not implemented.

- [ ] **Step 3: Implement `TEST_MODE=rate|vus` in `scripts/load_test_readonly.js`**

Keep GET-only behavior. Use constant-arrival-rate executors split over three endpoints in rate mode and a fixed-VU executor in VU mode. Add explicit thresholds for p95 ≤ 2.000 ms and failure <1%; include tagged endpoint metrics and safe summary export.

- [ ] **Step 4: Run stub tests and k6 syntax validation**

Run: `bash scripts/tests/load_test_readonly_smoke.sh`
Run: `k6 inspect scripts/load_test_readonly.js`
Expected: PASS; stub observes only GET requests and summary JSON parses.

- [ ] **Step 5: Document sequential Fedora Fish commands and stop conditions**

Document 100, 250, then 500 RPS as separate user-run commands, only advancing after review; document 1.000 VU separate run, SSH monitoring, output verification of Azure `base_url`, and risk/stop conditions. Include warning that VM may become unavailable.

- [ ] **Step 6: Verify docs and test output**

Run: `git diff --check`
Run: `bash scripts/tests/load_test_readonly_smoke.sh`
Expected: PASS; runbook commands use Fish syntax and never target localhost by default.

### Task 2: Disposable KRS race data lifecycle

**Files:**
- Create: `scripts/race_data.py`
- Create: `backend/tests/test_race_data.py`
- Modify: `docs/load-test-runbook.md`

**Interfaces:**
- `python scripts/race_data.py create --run-id RUN_ID --students N --credentials-file PATH` creates N students and one capacity-1 class with IDs prefixed by validated `RUN_ID`; it generates credentials into a new mode-0600 JSON file and refuses to overwrite an existing file.
- `python scripts/race_data.py inspect --run-id RUN_ID` reports only matching IDs, capacity/fill count, and member counts; no password hashes.
- `python scripts/race_data.py cleanup --run-id RUN_ID` deletes only entities whose IDs exactly match that run prefix, in FK-safe order; absent/partial run is idempotent.
- CLI reads DB config from existing backend environment; generated passwords never appear on command line or stdout.

- [ ] **Step 1: Write lifecycle tests against isolated test DB**

Assert create makes N disposable active students plus one class with capacity 1, inspect finds only run-owned rows, cleanup removes only run-owned rows, seed rows remain, and repeated cleanup succeeds. Reject malformed run IDs before DB changes.

- [ ] **Step 2: Run lifecycle tests and confirm they fail**

Run: `cd backend && .venv/bin/pytest -q tests/test_race_data.py`
Expected: FAIL because CLI/service is absent.

- [ ] **Step 3: Implement scoped create/inspect/cleanup in `scripts/race_data.py`**

Use existing `User`, `Mahasiswa`, `Kelas` models and auth password hashing. Generate unique IDs from validated run ID, use transaction boundaries, enforce capacity 1, and ensure cleanup deletes only exact prefixed entities.

- [ ] **Step 4: Run lifecycle tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_race_data.py`
Expected: PASS; verify seed users/classes unchanged in test DB.

- [ ] **Step 5: Add safe VM provisioning and cleanup runbook**

Document SSH execution inside app directory/venv, use generated credentials file with mode 0600, generate RUN_ID, inspect rows before/after, and cleanup only after recording race result. Include recovery instructions if provisioning stops partway.

### Task 3: Concurrent KRS race test and verification

**Files:**
- Create: `scripts/krs_race_test.js`
- Modify: `docs/load-test-runbook.md`
- Test: `scripts/tests/krs_race_stub.sh`

**Interfaces:**
- k6 env: `BASE_URL`, `RACE_USERS_FILE`, `RACE_CLASS_ID`, `OUTPUT_JSON`, plus standard metadata. `RACE_USERS_FILE` points to a mode-0600 local JSON file containing disposable `{nim,password}` entries and is never copied into output.
- k6 setup logs in each test student before measured concurrency; each student submits exactly one `POST /api/krs/isi` request for same class.
- Summary records status counts and race checks, not tokens/passwords. Expected exactly one 201 and N-1 409; any other status fails.
- Post-run SQL verification checks exact KRS item count and `kelas.terisi = 1 <= kapasitas = 1` for the run-owned class.

- [ ] **Step 1: Write stub test for race response and secret redaction**

Stub login returns unique tokens; simultaneous KRS calls return one 201 and remaining 409. Assert JSON records counts/checks and contains neither password nor token. Add failure case for extra 201, unexpected status, or incorrect DB verification input.

- [ ] **Step 2: Run stub test and confirm it fails**

Run: `bash scripts/tests/krs_race_stub.sh`
Expected: FAIL because race script is absent.

- [ ] **Step 3: Implement race scenario in `scripts/krs_race_test.js`**

Login in setup, synchronize one request per student into a single burst, count expected HTTP statuses explicitly, and emit secret-free timestamped JSON.

- [ ] **Step 4: Verify local stub behavior**

Run: `bash scripts/tests/krs_race_stub.sh`
Run: `k6 inspect scripts/krs_race_test.js`
Expected: PASS; only one 201 accepted, all other expected results 409, secrets absent.

- [ ] **Step 5: Document guarded user-run sequence**

Document create data on VM, securely transfer credential input to Fedora without shell history exposure, run race test once, inspect DB through SSH, save JSON, then cleanup exact run ID. Never rerun against same disposable records without recreating/resetting only those records.

### Task 4: Repository verification and handoff

**Files:**
- Verify all files above; no new changes unless verification finds a defect.

- [ ] **Step 1: Run full backend tests**

Run: `cd backend && .venv/bin/pytest -q tests/`
Expected: all existing tests pass; report any existing skip/warning accurately.

- [ ] **Step 2: Run all local load-test stubs and static checks**

Run: `bash scripts/tests/load_test_readonly_smoke.sh && bash scripts/tests/krs_race_stub.sh && k6 inspect scripts/load_test_readonly.js && k6 inspect scripts/krs_race_test.js && git diff --check`
Expected: all checks pass; no request sent to public domain.

- [ ] **Step 3: Review scope and risks**

Confirm diff does not alter seed data or deployment behavior, race cleanup is exact-prefix only, and docs state VM instance limitation and public downtime risk.
