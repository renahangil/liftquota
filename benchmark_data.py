"""Read and reconcile the released benchmark aggregates."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
import pyarrow.parquet as pq


RELEASE = Path(__file__).resolve().parent / "release"
SUPABASE_CA = RELEASE.parent / "supabase" / "certs" / "prod-ca-2021.crt"
POLICIES = ("random", "propensity", "uplift")
ARMS = ("control", "treated")
QUOTAS = (5, 10, 20)
BENCHMARK_FILE = "criteo-holdout.parquet"


def release_manifest():
    return json.loads((RELEASE / "manifest.json").read_bytes())


def benchmark_version(manifest):
    return manifest.get("benchmark_version", manifest["version"])


def release_data(filename, manifest):
    payload = (RELEASE / filename).read_bytes()
    if sha256(payload).hexdigest() != manifest["files"][filename]["sha256"]:
        raise ValueError("Release file checksum mismatch")
    return payload


def packaged_benchmark(manifest):
    return pq.read_table(BytesIO(release_data(BENCHMARK_FILE, manifest))).to_pylist()


def record_key(row):
    return tuple(row[key] or "" for key in ("kind", "quota", "policy", "other_policy", "arm"))


def database_benchmark(dsn, manifest, *, sslmode="verify-full"):
    tls = {"sslrootcert": str(SUPABASE_CA)} if sslmode == "verify-full" else {}
    with psycopg.connect(
        dsn, sslmode=sslmode, connect_timeout=4, row_factory=dict_row, **tls,
    ) as connection:
        connection.execute("SET LOCAL statement_timeout = '4s'")
        return connection.execute(
            """
            SELECT kind, quota, policy, other_policy, arm, rows, visits
            FROM liftquota.benchmark_aggregates
            WHERE release_version = %s AND parquet_sha256 = %s
            """,
            (benchmark_version(manifest), manifest["files"][BENCHMARK_FILE]["sha256"]),
        ).fetchall()


def load_benchmark(dsn, *, sslmode="verify-full"):
    manifest = release_manifest()
    packaged = packaged_benchmark(manifest)
    if not dsn:
        return packaged, "packaged"
    try:
        records = database_benchmark(dsn, manifest, sslmode=sslmode)
        if sorted(records, key=record_key) == sorted(packaged, key=record_key):
            return records, "database"
    except (psycopg.Error, ValueError):
        pass
    return packaged, "fallback"
