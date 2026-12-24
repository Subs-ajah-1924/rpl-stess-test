"""Hidden benchmark workload units used by the modular endpoint."""
from time import perf_counter

from sqlalchemy import select

from db import SessionLocal
from models import BenchmarkRecord


def fetch_benchmark_rows() -> list[tuple[int, int]]:
    """Read the fixed isolated dataset once, in deterministic order."""
    with SessionLocal() as session:
        rows = session.execute(
            select(BenchmarkRecord.id, BenchmarkRecord.weight).order_by(
                BenchmarkRecord.id
            )
        ).all()
    return [(row.id, row.weight) for row in rows]


def calculate_checksum(rows: list[tuple[int, int]], iterations: int) -> int:
    checksum = 0
    for _ in range(iterations):
        for record_id, weight in rows:
            checksum += record_id * weight
    return checksum


def run_modular_benchmark(iterations: int) -> dict:
    started = perf_counter()
    rows = fetch_benchmark_rows()
    checksum = calculate_checksum(rows, iterations)
    elapsed_ms = (perf_counter() - started) * 1000
    return {
        "variant": "modular",
        "iterations": iterations,
        "result_count": len(rows),
        "checksum": checksum,
        "duration_ms": round(elapsed_ms, 3),
    }
