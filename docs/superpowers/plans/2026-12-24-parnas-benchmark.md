# Parnas Benchmark Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add equivalent monolithic and modular benchmark endpoints, comparison page, and external k6 script for RPS, p95 latency, and error rate.

**Architecture:** Two authenticated-or-explicitly-gated benchmark endpoints run the same read-only PostgreSQL workload and return identical schema. Monolithic endpoint keeps orchestration in one handler; modular endpoint delegates same operations to focused modules. `/benchmark` displays paired results; k6 remains authoritative for load metrics.

**Tech Stack:** FastAPI, SQLAlchemy/PostgreSQL, vanilla HTML/CSS/JS, k6, pytest.

**Spec:** `docs/benchmark-parnas-design.md`

## Global Constraints

- Same input, benchmark dataset, SQL workload, algorithm, and response schema for both endpoints.
- Benchmark requests must not mutate KRS or quota tables.
- Do not weaken or change production KRS authorization.
- Do not claim 500 RPS until measured on target environment.
- Results must include environment, commit/version, worker count, duration, and DB configuration.
- Parnas comparison measures this workload's structural overhead; it does not claim modularity generally improves speed.

## Review Focus

- Malformed/oversized benchmark request → reject safely with 422 and bounded workload test (Task 1).
- Missing/invalid benchmark access configuration → endpoint denied; no production exposure test (Task 1).
- Concurrent requests → both variants remain read-only and equivalent test (Task 1).
- Empty/failed k6 result → page shows clear error/empty state test (Task 3).
- Different timing/data contamination → separate paired sample reporting and isolated benchmark dataset documented/tested (Task 2/4).

---

### Task 1: Benchmark API and modular workload

**Files:**
- Modify: `backend/main.py`
- Create: `backend/benchmark/__init__.py`
- Create: `backend/benchmark/service.py`
- Test: `backend/tests/test_benchmark.py`

**Interfaces:**
- `POST /api/benchmark/monolithic` and `POST /api/benchmark/modular`, request `{"iterations": int}`.
- Each response: `{"variant": str, "iterations": int, "result_count": int, "checksum": int, "duration_ms": float}`.
- Iterations constrained to `1..1000`; benchmark API available only when `BENCHMARK_ENABLED=true`.

- [x] **Step 1: Write failing tests** for disabled access (404), iterations bounds (422), same results/checksum, and unchanged KRS/quota rows.
- [x] **Step 2: Run benchmark tests and verify expected failures.**
- [x] **Step 3: Implement monolithic handler** using one bounded read-only SQLAlchemy query/work loop against dedicated benchmark rows.
- [x] **Step 4: Implement modular endpoint** delegating equivalent work to `benchmark/service.py`; match response fields and result values.
- [x] **Step 5: Run API + PostgreSQL tests** and verify both endpoint outputs match and state remains unchanged.

### Task 2: Benchmark dataset and safe configuration

**Files:**
- Modify: `backend/models.py`
- Create: Alembic migration in `backend/alembic/versions/`
- Modify: `backend/config.py`, `.env.example`, `backend/seed.py`
- Test: `backend/tests/test_benchmark.py`

**Interfaces:**
- Add isolated, deterministic benchmark records (not KRS or `kelas` quota records).
- `BENCHMARK_ENABLED` defaults false; `.env.example` documents opt-in and benchmark-only use.

- [x] **Step 1: Add failing test** asserting benchmark dataset exists after seed and remains unchanged by both routes.
- [x] **Step 2: Run test and verify it fails** due to absent benchmark fixture/config.
- [x] **Step 3: Add deterministic benchmark table/seed and Alembic migration** without touching production KRS data.
- [x] **Step 4: Verify fresh DB upgrade, seed idempotence, and `alembic check`.**

### Task 3: Comparison page

**Files:**
- Create: `frontend/siakad-krs/benchmark.html`
- Create: `frontend/siakad-krs/js/benchmark.js`
- Modify: `backend/main.py` only if static serving needs explicit route

**Interfaces:**
- Page path: `/benchmark`.
- Controls: iterations per request and paired run count; run both endpoints sequentially in alternating order.
- Display per-variant median client latency, success/error counts, plus environment context; label browser timing as exploratory, not k6 RPS/p95.

- [x] **Step 1: Add test** that `/benchmark` and its JS asset load, and that disabled endpoints show a clear UI error.
- [x] **Step 2: Verify test fails** before page exists.
- [x] **Step 3: Build minimal accessible page** with paired runs, alternating order, empty/error states, and no claims of load-test accuracy.
- [x] **Step 4: Run JavaScript syntax checks and browser/UI smoke test.**

### Task 4: k6 comparison script and run instructions

**Files:**
- Create: `scripts/benchmark_compare.js`
- Modify: `README.md`
- Test: k6 script syntax/short smoke run against local service

**Interfaces:**
- Environment variables: `BASE_URL`, `BENCH_ITERATIONS`, `DURATION`, `RATE`, `VUS`, `BENCHMARK_TOKEN` if access requires auth.
- Report per-endpoint RPS, p95 latency, error rate, and JSON output; use equal workload and separate tagged metrics.

- [x] **Step 1: Define smoke-run command** with low rate/duration and verify current script fails because it does not exist.
- [x] **Step 2: Add k6 scenarios** with equal request bodies, endpoint tags, thresholds, and JSON summary output.
- [x] **Step 3: Document opt-in, dataset setup, k6 external-host requirement, and environment metadata.**
- [x] **Step 4: Run syntax check and short smoke test**; verify both endpoint groups appear in summary.
