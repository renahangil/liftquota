"""Exercise the benchmark publication and read paths against disposable PostgreSQL."""

from hashlib import sha256
import json
import os
from pathlib import Path
import socket

import psycopg
from psycopg.conninfo import make_conninfo
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import benchmark_data
from scripts.load_benchmark import load_sql


MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase/migrations/20261210224314_benchmark_aggregates.sql"
)
TABLE = "liftquota.benchmark_aggregates"
DATABASE = "liftquota_integration"
ADMIN = "liftquota_test_admin"
READER = "liftquota_reader"
BUDGET = 400_000_000
SYNTHETIC_ROWS = [
    dict(kind="eligible", quota=None, policy=None, other_policy=None,
         arm="control", rows=100, visits=7),
    dict(kind="eligible", quota=None, policy=None, other_policy=None,
         arm="treated", rows=100, visits=11),
    dict(kind="selected", quota=10, policy="uplift", other_policy=None,
         arm="treated", rows=10, visits=3),
    dict(kind="overlap", quota=10, policy="random", other_policy="uplift",
         arm=None, rows=4, visits=None),
]


@pytest.fixture(scope="module")
def admin_dsn():
    port = os.environ.get("LIFTQUOTA_POSTGRES_TEST_PORT")
    if not port:
        pytest.skip("Set LIFTQUOTA_POSTGRES_TEST_PORT to run the PostgreSQL suite")
    dsn = make_conninfo(
        host="127.0.0.1", hostaddr="127.0.0.1", port=int(port),
        dbname=DATABASE, user=ADMIN, password=ADMIN,
        sslmode="disable", connect_timeout=5,
    )
    with psycopg.connect(dsn) as connection:
        assert 170000 <= connection.info.server_version < 180000
        assert connection.execute("SELECT current_database()").fetchone() == (DATABASE,)
        connection.execute(MIGRATION.read_text(encoding="utf-8"))
    try:
        yield dsn
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(f"DROP TABLE {TABLE}; DROP SCHEMA liftquota; DROP ROLE {READER}")


@pytest.fixture
def db(admin_dsn):
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(f"TRUNCATE {TABLE}")
        yield connection


@pytest.fixture
def reader_dsn(db):
    db.execute(f"ALTER ROLE {READER} LOGIN PASSWORD '{READER}'")
    try:
        yield make_conninfo(db.info.dsn, user=READER, password=READER)
    finally:
        db.execute(f"ALTER ROLE {READER} NOLOGIN PASSWORD NULL")


@pytest.fixture
def release(tmp_path, monkeypatch):
    filename = benchmark_data.BENCHMARK_FILE
    parquet = tmp_path / filename
    pq.write_table(pa.Table.from_pylist(SYNTHETIC_ROWS), parquet)
    manifest = {
        "version": "9.9.1",
        "benchmark_version": "9.9.0",
        "files": {filename: {"sha256": sha256(parquet.read_bytes()).hexdigest()}},
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(benchmark_data, "RELEASE", tmp_path)
    return manifest, benchmark_data.packaged_benchmark(manifest)


def assert_database_records(dsn, manifest, expected):
    rows = benchmark_data.database_benchmark(dsn, manifest, sslmode="disable")
    assert sorted(rows, key=benchmark_data.record_key) == sorted(
        expected, key=benchmark_data.record_key
    )


def test_t01_migration_creates_private_schema_table_and_read_policy(db):
    assert db.execute(
        "SELECT relrowsecurity FROM pg_class WHERE oid = %s::regclass", (TABLE,)
    ).fetchone() == (True,)
    assert db.execute(
        "SELECT rolcanlogin FROM pg_roles WHERE rolname = %s", (READER,)
    ).fetchone() == (False,)
    assert db.execute(
        """
        SELECT has_schema_privilege(%s, 'liftquota', 'USAGE'),
               has_schema_privilege('public', 'liftquota', 'USAGE'),
               has_table_privilege(%s, %s, 'SELECT'),
               has_table_privilege('public', %s, 'SELECT')
        """, (READER, READER, TABLE, TABLE)
    ).fetchone() == (True, False, True, False)
    assert db.execute(
        """
        SELECT cmd FROM pg_policies
        WHERE schemaname = 'liftquota' AND tablename = 'benchmark_aggregates'
          AND roles = ARRAY['liftquota_reader']::name[]
        """
    ).fetchall() == [("SELECT",)]


def test_t02_initial_load_publishes_every_record(db, admin_dsn, release):
    manifest, rows = release
    assert rows == SYNTHETIC_ROWS
    db.execute(load_sql(manifest, rows))
    assert db.execute(f"SELECT count(*) FROM {TABLE}").fetchone() == (len(rows),)
    assert_database_records(admin_dsn, manifest, rows)


def test_t03_identical_load_does_not_duplicate_or_rewrite_rows(db, release):
    statement = load_sql(*release)
    db.execute(statement)
    before = db.execute(f"SELECT ctid, xmin FROM {TABLE} ORDER BY ctid").fetchall()
    db.execute(statement)
    assert len(before) == len(SYNTHETIC_ROWS)
    assert db.execute(f"SELECT ctid, xmin FROM {TABLE} ORDER BY ctid").fetchall() == before


def test_t04_existing_benchmark_version_rejects_different_parquet_hash(db, admin_dsn, release):
    manifest, rows = release
    db.execute(load_sql(manifest, rows))
    conflicting = dict(
        manifest, version="9.9.2",
        files={benchmark_data.BENCHMARK_FILE: {"sha256": "0" * 64}},
    )
    with pytest.raises(psycopg.errors.RaiseException, match="different Parquet hash"):
        db.execute(load_sql(conflicting, rows))
    db.rollback()
    assert_database_records(admin_dsn, manifest, rows)
    assert db.execute(f"SELECT count(*) FROM {TABLE}").fetchone() == (len(rows),)


@pytest.mark.parametrize("changes", [
    {"rows": 0}, {"visits": 101}, {"kind": "unknown"}, {"quota": 10},
    {"arm": "unknown"}, {"visits": None},
])
def test_t05_check_constraints_reject_invalid_aggregates(db, release, changes):
    manifest, rows = release
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(load_sql(manifest, [dict(rows[0], **changes)]))
    db.rollback()
    assert db.execute(f"SELECT count(*) FROM {TABLE}").fetchone() == (0,)


def test_t05_unique_key_treats_null_dimensions_as_equal(db, release):
    db.execute(load_sql(*release))
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute(f"INSERT INTO {TABLE} SELECT * FROM {TABLE} WHERE kind = 'eligible'")


def test_t06_failed_load_rolls_back_insertions_and_updates(db, admin_dsn, release):
    manifest, rows = release
    db.execute(load_sql(manifest, rows[:1]))
    db.execute(f"""
        CREATE FUNCTION pg_temp.fail_publication() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'injected failure after publication rows were written';
        END;
        $$;
        CREATE TRIGGER fail_publication AFTER INSERT ON {TABLE}
        FOR EACH STATEMENT EXECUTE FUNCTION pg_temp.fail_publication();
    """)
    try:
        attempted = [dict(rows[0], visits=8), *rows[1:]]
        with pytest.raises(psycopg.errors.RaiseException, match="after publication rows"):
            db.execute(load_sql(manifest, attempted))
        db.rollback()
        assert_database_records(admin_dsn, manifest, rows[:1])
    finally:
        db.execute(f"DROP TRIGGER fail_publication ON {TABLE}")


def test_t07_reader_can_select_but_cannot_write(db, reader_dsn, release):
    manifest, rows = release
    db.execute(load_sql(manifest, rows))
    assert_database_records(reader_dsn, manifest, rows)
    statements = [
        f"INSERT INTO {TABLE} DEFAULT VALUES",
        f"UPDATE {TABLE} SET visits = 0",
        f"DELETE FROM {TABLE}",
        f"TRUNCATE {TABLE}",
        "CREATE TABLE liftquota.reader_write (id integer)",
    ]
    with psycopg.connect(reader_dsn, autocommit=True) as reader:
        assert reader.execute("SELECT current_user").fetchone() == (READER,)
        for statement in statements:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                reader.execute(statement)
    assert_database_records(reader_dsn, manifest, rows)


def test_t08_app_reconciles_database_and_packaged_parquet(db, reader_dsn, release):
    manifest, rows = release
    db.execute(load_sql(manifest, rows))
    actual, source = benchmark_data.load_benchmark(reader_dsn, sslmode="disable")
    assert source == "database"
    assert sorted(actual, key=benchmark_data.record_key) == sorted(rows, key=benchmark_data.record_key)

    db.execute(f"UPDATE {TABLE} SET visits = 0 WHERE kind = 'eligible'")
    assert benchmark_data.load_benchmark(reader_dsn, sslmode="disable") == (rows, "fallback")


def test_t09_unavailable_database_uses_packaged_parquet(admin_dsn, release):
    _, rows = release
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as unavailable:
        # Keep the port reserved without listening so another process cannot take it.
        unavailable.bind(("127.0.0.1", 0))
        dsn = make_conninfo(admin_dsn, port=unavailable.getsockname()[1])
        assert benchmark_data.load_benchmark(dsn) == (rows, "fallback")


def test_t10_storage_budget_blocks_publication_but_preserves_reads(db, reader_dsn, release):
    manifest, rows = release
    size_query = "SELECT pg_database_size(current_database())"
    assert db.execute(size_query).fetchone()[0] < BUDGET
    db.execute(load_sql(manifest, rows[:1]))

    # EXTERNAL prevents TOAST compression. PostgreSQL drops the temporary table
    # and its storage when the fixture closes the connection.
    db.execute("CREATE TEMP TABLE budget_padding (payload bytea)")
    db.execute("ALTER TABLE budget_padding ALTER COLUMN payload SET STORAGE EXTERNAL")
    db.execute(
        "INSERT INTO budget_padding SELECT repeat('x', 1048576)::bytea "
        "FROM generate_series(1, 400)"
    )
    assert db.execute(size_query).fetchone()[0] >= BUDGET
    with pytest.raises(psycopg.errors.RaiseException, match="storage budget reached"):
        db.execute(load_sql(manifest, rows))
    db.rollback()
    assert_database_records(reader_dsn, manifest, rows[:1])
