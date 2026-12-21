import gzip
import json
import os

import pytest

from scripts.ingest_criteo import COLUMNS, ingest


def write_source(path, rows, header=COLUMNS):
    with gzip.open(path, "wt", encoding="ascii", newline="") as output:
        output.write("\n".join(",".join(row) for row in [header, *rows]))


def test_ingest_reconciles_parquet_and_accounts_for_bad_rows(tmp_path):
    source = tmp_path / "fixture.csv.gz"
    control = ["1.25"] * 12 + ["0", "0", "1", "0"]
    treated = ["1.25"] * 12 + ["1", "1", "1", "1"]
    write_source(source, [
        control, treated, treated,
        [""] + control[1:],
        ["inf"] + control[1:],
        control[:12] + ["2"] + control[13:],
        control + ["extra"],
    ])

    options = {"docker_image": os.environ.get("LIFTQUOTA_TEST_DUCKDB_IMAGE"), "fixture": True}
    first = ingest(source, tmp_path, **options)
    second = ingest(source, tmp_path, **options)
    manifest = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
    repeated = json.loads((second / "manifest.json").read_text(encoding="utf-8"))
    counts = manifest["counts"]
    assert first != second
    assert manifest["source"]["sha256"] == repeated["source"]["sha256"]
    assert counts == repeated["counts"]
    assert manifest["source"]["rows"] == 7
    assert counts["csv_rejections"] == 1
    assert counts["domain_rejections"] == 3
    assert counts["nulls_by_column"]["f0"] == 1
    assert counts["invalid_by_column"]["f0"] == 1
    assert counts["invalid_by_column"]["treatment"] == 1
    assert counts["accepted"] == counts["parquet"] == 3
    assert counts["duplicate_groups"] == counts["duplicate_extra_rows"] == 1
    assert [(arm["rows"], arm["visits"], arm["conversions"], arm["exposures"])
            for arm in counts["by_arm"]] == [(1, 1, 0, 0), (2, 2, 2, 2)]


def test_ingest_rejects_wrong_checksum_and_header(tmp_path):
    source = tmp_path / "fixture.csv.gz"
    write_source(source, [], tuple(reversed(COLUMNS)))
    with pytest.raises(ValueError, match="SHA-256"):
        ingest(source, tmp_path)
    with pytest.raises(ValueError, match="Unexpected CSV header"):
        ingest(source, tmp_path, fixture=True)
    assert list(tmp_path.iterdir()) == [source]
