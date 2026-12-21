"""Validate the corrected Criteo CSV and reconcile its DuckDB and Parquet copies."""

import argparse
import gzip
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


FEATURES = tuple(f"f{i}" for i in range(12))
LABELS = ("treatment", "conversion", "visit", "exposure")
COLUMNS = FEATURES + LABELS
SCHEMA = dict.fromkeys(FEATURES, "DOUBLE") | dict.fromkeys(LABELS, "UTINYINT")
SHA256 = "2716e1bf0fd157a93b5bf86924d9088419dfbac2022c6cd90030220634f616dc"
EXPECTED_ROWS = 13_979_592
SOURCE = ("https://huggingface.co/datasets/criteo/criteo-uplift/resolve/"
          "8281178/criteo-research-uplift-v2.1.csv.gz")
REPO = Path(__file__).resolve().parents[1]


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def count_source_rows(path):
    # The published schema is a numeric CSV, with one record per physical line.
    with gzip.open(path, "rb") as stream:
        header = stream.readline().rstrip(b"\r\n").decode("ascii")
        if header.split(",") != list(COLUMNS):
            raise ValueError(f"Unexpected CSV header: {header}")
        rows = 0
        last_byte = b"\n"
        while chunk := stream.read(8 * 1024 * 1024):
            rows += chunk.count(b"\n")
            last_byte = chunk[-1:]
        return rows + (last_byte != b"\n")


def sql_literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def arm_query(relation):
    return f"""
        SELECT treatment, count(*) AS rows,
            count_if(visit = 1) AS visits,
            count_if(conversion = 1) AS conversions,
            count_if(exposure = 1) AS exposures,
            count_if(conversion = 1 AND visit = 0) AS conversions_without_visit,
            cast(sum(hash({', '.join(COLUMNS)})) AS VARCHAR) AS row_hash_sum
        FROM {relation}
        GROUP BY treatment ORDER BY treatment
    """


def ingest_sql(source, spill_directory):
    columns = ", ".join(COLUMNS)
    schema = ", ".join(f"'{name}': 'VARCHAR'" for name in COLUMNS)
    invalid = {name: f"NOT coalesce(isfinite(try_cast({name} AS DOUBLE)), false)"
               for name in FEATURES}
    invalid.update({name: f"{name} NOT IN ('0', '1') OR {name} IS NULL" for name in LABELS})
    invalid_row = " OR ".join(f"({expr})" for expr in invalid.values())
    null_counts = ", ".join(f"{name} := count(*) FILTER (WHERE {name} IS NULL)"
                            for name in COLUMNS)
    invalid_counts = ", ".join(f"{name} := count(*) FILTER (WHERE {name} IS NOT NULL AND ({expr}))"
                               for name, expr in invalid.items())
    bad_fields = ", ".join(f"case when {expr} then '{name}' end" for name, expr in invalid.items())
    typed = ", ".join(f"cast({name} AS {kind}) AS {name}" for name, kind in SCHEMA.items())
    parquet = "read_parquet('criteo.parquet')"
    return f"""
        SET memory_limit = '640MB';
        SET threads = 2;
        SET preserve_insertion_order = false;
        SET temp_directory = {sql_literal(spill_directory)};
        CREATE TEMP TABLE parsed AS
            SELECT * FROM read_csv({sql_literal(source)}, columns = {{{schema}}},
                auto_detect = false, header = true, delim = ',', quote = '', escape = '',
                compression = 'gzip', strict_mode = true, store_rejects = true,
                rejects_limit = 0, parallel = false);
        COPY (
            SELECT version() AS duckdb, count(*) AS parsed,
                count(*) FILTER (WHERE {invalid_row}) AS domain_rejections,
                (SELECT count(DISTINCT line) FROM reject_errors) AS csv_rejections,
                struct_pack({null_counts}) AS nulls_by_column,
                struct_pack({invalid_counts}) AS invalid_by_column
            FROM parsed
        ) TO 'source_audit.json' (FORMAT JSON, ARRAY true);
        COPY (
            SELECT line, column_name, error_type
            FROM reject_errors ORDER BY line, column_idx, error_type LIMIT 20
        ) TO 'csv_exceptions.json' (FORMAT JSON, ARRAY true);
        COPY (
            SELECT concat_ws(',', {bad_fields}) AS fields, count(*) AS rows
            FROM parsed WHERE {invalid_row}
            GROUP BY fields ORDER BY rows DESC, fields LIMIT 20
        ) TO 'domain_exceptions.json' (FORMAT JSON, ARRAY true);
        CREATE TABLE criteo AS SELECT {typed} FROM parsed WHERE NOT ({invalid_row});
        DROP TABLE parsed;
        COPY ({arm_query('criteo')}) TO 'accepted_arms.json' (FORMAT JSON, ARRAY true);
        COPY (
            SELECT count(*) FILTER (WHERE frequency > 1) AS duplicate_groups,
                coalesce(sum(frequency - 1), 0) AS duplicate_extra_rows
            FROM (SELECT count(*) AS frequency FROM criteo GROUP BY {columns})
        ) TO 'duplicates.json' (FORMAT JSON, ARRAY true);
        COPY criteo TO 'criteo.parquet' (FORMAT PARQUET, COMPRESSION ZSTD);
        COPY (
            SELECT column_name, column_type FROM (DESCRIBE SELECT * FROM {parquet})
        ) TO 'parquet_schema.json' (FORMAT JSON, ARRAY true);
        COPY ({arm_query(parquet)}) TO 'parquet_arms.json' (FORMAT JSON, ARRAY true);
        COPY (
            (SELECT * FROM {parquet} WHERE treatment = 0 ORDER BY hash({columns}), {columns} LIMIT 5)
            UNION ALL
            (SELECT * FROM {parquet} WHERE treatment = 1 ORDER BY hash({columns}), {columns} LIMIT 5)
        ) TO 'sample.json' (FORMAT JSON, ARRAY true);
    """


def run_duckdb(source, output, duckdb_cli, docker_image):
    arguments = ["-batch", "-bail", "liftquota.duckdb"]
    spill_directory = "spill"
    if docker_image:
        command = [
            "docker", "run", "--rm", "--pull", "never", "--network", "none", "-i",
            "--mount", f"type=bind,source={source},target=/input.csv.gz,readonly",
            "--mount", f"type=bind,source={output},target=/output",
            "--workdir", "/output", "--entrypoint", "duckdb", docker_image, *arguments,
        ]
        source = "/input.csv.gz"
        spill_directory = "/tmp/liftquota-spill"
    else:
        command = [duckdb_cli, *arguments]
    sql = ingest_sql(source, spill_directory)
    subprocess.run(command, input=sql.encode("utf-8"), cwd=output, check=True)


def environment(data_root):
    packages = {}
    for name in ("numpy", "scipy", "scikit-learn", "pandas", "pyarrow", "metalearners", "pytest"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    # On Windows the shared Python environment already contains psutil.
    try:
        import psutil
    except ImportError:
        available_ram = None
    else:
        available_ram = psutil.virtual_memory().available
    return {
        "python": sys.version,
        "packages": packages,
        "available_ram_bytes": available_ram,
        "free_disk_bytes": shutil.disk_usage(data_root).free,
    }


def build_manifest(output, raw_rows, checksum, source, fixture, runtime):
    def read_json(name):
        return json.loads((output / f"{name}.json").read_text(encoding="utf-8"))

    audit, = read_json("source_audit")
    arms = read_json("accepted_arms")
    accepted = sum(arm["rows"] for arm in arms)
    if raw_rows != audit["parsed"] + audit["csv_rejections"]:
        raise ValueError("Physical CSV records do not reconcile with parsed and rejected rows.")
    if audit["parsed"] != accepted + audit["domain_rejections"] or arms != read_json("parquet_arms"):
        raise ValueError("Accepted CSV rows do not reconcile with Parquet.")
    if [arm["treatment"] for arm in arms] != [0, 1]:
        raise ValueError("Expected valid rows in both treatment arms.")
    parquet_schema = [(column["column_name"], column["column_type"])
                      for column in read_json("parquet_schema")]
    if parquet_schema != list(SCHEMA.items()):
        raise ValueError("Parquet column names or types differ from the ingestion schema.")
    return {
        "manifest_version": 1,
        "dataset": "synthetic fixture" if fixture else "Criteo Uplift v2.1",
        "source": {"url": None if fixture else SOURCE, "file": source.name,
                   "bytes": source.stat().st_size, "sha256": checksum, "rows": raw_rows},
        "environment": runtime,
        "schema": SCHEMA,
        "duckdb": audit.pop("duckdb"),
        "counts": {**audit, "accepted": accepted, "parquet": accepted, "by_arm": arms,
                   **read_json("duplicates")[0]},
        "parquet_sha256": sha256(output / "criteo.parquet"),
    }


def ingest(source, data_root, duckdb_cli="duckdb", docker_image=None, fixture=False):
    source = source.resolve(strict=True)
    data_root = data_root.resolve(strict=True)
    if source.is_relative_to(REPO) or data_root.is_relative_to(REPO):
        raise ValueError("Keep the source and output outside the Git checkout.")
    runtime = environment(data_root)
    checksum = sha256(source)
    if not fixture and checksum != SHA256:
        raise ValueError("Source SHA-256 does not match the corrected Criteo release.")
    rows = count_source_rows(source)
    if not fixture and rows != EXPECTED_ROWS:
        raise ValueError(f"Expected {EXPECTED_ROWS} source rows, found {rows}.")
    with tempfile.TemporaryDirectory(prefix="ingest-", dir=data_root) as staging:
        output = Path(staging) / "output"
        output.mkdir()
        run_duckdb(source, output, duckdb_cli, docker_image)
        if sha256(source) != checksum:
            raise ValueError("The source changed during ingestion.")
        manifest = build_manifest(output, rows, checksum, source, fixture, runtime)
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        destination = data_root / f"run-{checksum[:12]}-{Path(staging).name.removeprefix('ingest-')}"
        return output.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("data_root", type=Path, help="Existing data directory outside the checkout")
    engine = parser.add_mutually_exclusive_group()
    engine.add_argument("--duckdb-cli", default="duckdb")
    engine.add_argument("--docker-image", help="Existing local image containing the DuckDB CLI")
    options = parser.parse_args()
    try:
        destination = ingest(options.source, options.data_root, options.duckdb_cli, options.docker_image)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Ingestion failed: {error}\n")
    print(destination / "manifest.json")


if __name__ == "__main__":
    main()
