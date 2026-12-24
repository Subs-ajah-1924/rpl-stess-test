"""Tests for isolated benchmark records and the paired benchmark API."""
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy import delete

import main
from config import settings
from db import SessionLocal, engine
from models import BenchmarkRecord, Kelas, KRSItem
from seed import seed_data

client = TestClient(main.app, raise_server_exceptions=False)


def test_seed_creates_deterministic_isolated_benchmark_records():
    seed_data()
    with SessionLocal() as session:
        rows = session.scalars(
            select(BenchmarkRecord).order_by(BenchmarkRecord.id)
        ).all()
        krs_count = session.scalar(select(func.count()).select_from(KRSItem))
        kelas_usage = session.scalar(select(func.sum(Kelas.terisi)))

    assert len(rows) == 100
    assert rows[0].payload == "benchmark-row-0001"
    assert rows[-1].payload == "benchmark-row-0100"
    assert krs_count == 0
    assert kelas_usage == 314


def test_seed_repairs_missing_benchmark_rows_when_existing_users_are_present():
    with SessionLocal() as session:
        session.execute(delete(BenchmarkRecord))
        session.commit()

    seed_data()

    with SessionLocal() as session:
        count = session.scalar(select(func.count()).select_from(BenchmarkRecord))
    assert count == 100


def test_benchmark_flag_defaults_to_disabled():
    assert settings.benchmark_enabled is False
    response = client.post("/api/benchmark/monolithic", json={"iterations": 2})
    assert response.status_code == 404


def test_benchmark_records_remain_unchanged_after_both_variants():
    with SessionLocal() as session:
        before = session.scalar(select(func.count()).select_from(BenchmarkRecord))
        before_krs = session.scalar(select(func.count()).select_from(KRSItem))
        before_kuota = session.scalar(select(func.sum(Kelas.terisi)))

    settings.benchmark_enabled = True
    try:
        mono = client.post("/api/benchmark/monolithic", json={"iterations": 7})
        modular = client.post("/api/benchmark/modular", json={"iterations": 7})
    finally:
        settings.benchmark_enabled = False

    assert mono.status_code == 200
    assert modular.status_code == 200
    assert set(mono.json()) == {
        "variant", "iterations", "result_count", "checksum", "duration_ms"
    }
    assert set(modular.json()) == set(mono.json())
    assert mono.json()["iterations"] == modular.json()["iterations"] == 7
    assert mono.json()["result_count"] == modular.json()["result_count"] == 100
    assert mono.json()["checksum"] == modular.json()["checksum"]

    with SessionLocal() as session:
        count = session.scalar(select(func.count()).select_from(BenchmarkRecord))
        krs_count = session.scalar(select(func.count()).select_from(KRSItem))
        kelas_usage = session.scalar(select(func.sum(Kelas.terisi)))
    assert count == 100
    assert krs_count == 0
    assert count == before
    assert krs_count == before_krs
    assert kelas_usage == before_kuota == 314


def test_benchmark_rejects_iterations_outside_bounds():
    settings.benchmark_enabled = True
    try:
        low = client.post("/api/benchmark/monolithic", json={"iterations": 0})
        high = client.post("/api/benchmark/modular", json={"iterations": 1001})
    finally:
        settings.benchmark_enabled = False
    assert low.status_code == 422
    assert high.status_code == 422


def test_benchmark_variants_are_equivalent_under_concurrent_requests():
    settings.benchmark_enabled = True
    try:
        def request(path):
            return client.post(path, json={"iterations": 20})

        paths = [
            "/api/benchmark/monolithic",
            "/api/benchmark/modular",
        ] * 5
        with ThreadPoolExecutor(max_workers=10) as executor:
            responses = list(executor.map(request, paths))
    finally:
        settings.benchmark_enabled = False
    assert all(response.status_code == 200 for response in responses)
    assert {response.json()["checksum"] for response in responses} == {sum(
        record_id * ((record_id % 13) + 1)
        for _ in range(20)
        for record_id in range(1, 101)
    )}
    assert {response.json()["result_count"] for response in responses} == {100}


def test_benchmark_page_and_script_are_served():
    page = client.get("/benchmark")
    script = client.get("/js/benchmark.js")
    assert page.status_code == 200
    assert 'id="benchmark-results"' in page.text
    assert script.status_code == 200
    assert "Benchmark tidak aktif" in script.text
