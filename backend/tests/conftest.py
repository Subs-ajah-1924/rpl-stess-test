"""Test setup: arahkan aplikasi ke database tes sebelum modul di-import."""
import os
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "sqlite+pysqlite:////tmp/testing_rpl_test.db",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def reset_database():
    from db import Base, engine
    import models  # noqa: F401  (daftarkan model ke metadata)
    from seed import seed_data

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_data()
    yield
