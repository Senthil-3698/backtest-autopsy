import os

import pytest
from sqlalchemy import create_engine, text


@pytest.fixture()
def db_url(tmp_path):
    """SQLite per test by default; set BA_TEST_DATABASE_URL to run the suite on PostgreSQL.

    The PostgreSQL database is wiped before each test, so point it at a dedicated test database.
    """
    url = os.environ.get("BA_TEST_DATABASE_URL")
    if not url:
        return f"sqlite:///{tmp_path}/test.db"
    eng = create_engine(url)
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    eng.dispose()
    return url
