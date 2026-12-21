"""Generate a transactional SQL load from the checksummed release Parquet."""

from argparse import ArgumentParser
import json

from psycopg import sql

from benchmark_data import BENCHMARK_FILE, benchmark_version, packaged_benchmark, release_manifest


def load_sql(manifest, records):
    return sql.SQL("""
BEGIN;
LOCK TABLE liftquota.benchmark_aggregates IN SHARE ROW EXCLUSIVE MODE;
DO $load$
BEGIN
    IF pg_database_size(current_database()) >= 400000000 THEN
        RAISE EXCEPTION 'LiftQuota database storage budget reached';
    END IF;
    IF EXISTS (
        SELECT FROM liftquota.benchmark_aggregates
        WHERE release_version = {version} AND parquet_sha256 <> {digest}
    ) THEN
        RAISE EXCEPTION 'LiftQuota release version already uses a different Parquet hash';
    END IF;
END
$load$;

INSERT INTO liftquota.benchmark_aggregates
    (release_version, parquet_sha256, kind, quota, policy, other_policy, arm, rows, visits)
SELECT {version}, {digest}, kind, quota, policy, other_policy, arm, rows, visits
FROM jsonb_to_recordset({records}::jsonb)
     AS r(kind text, quota smallint, policy text, other_policy text, arm text, rows bigint, visits bigint)
ON CONFLICT (release_version, kind, quota, policy, other_policy, arm)
DO UPDATE SET rows = excluded.rows, visits = excluded.visits
WHERE (benchmark_aggregates.rows, benchmark_aggregates.visits)
      IS DISTINCT FROM (excluded.rows, excluded.visits);
COMMIT;
""").format(
        version=sql.Literal(benchmark_version(manifest)),
        digest=sql.Literal(manifest["files"][BENCHMARK_FILE]["sha256"]),
        records=sql.Literal(json.dumps(records, separators=(",", ":"))),
    ).as_string()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.parse_args()
    manifest = release_manifest()
    print(load_sql(manifest, packaged_benchmark(manifest)))
