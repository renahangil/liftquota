"""Regression tests for the reserved fold and quota ordering."""

import json

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

pytest.importorskip("metalearners")

from scripts.develop_policies import load_development, top_order
from scripts.validate_criteo import FEATURES, FINAL_TEST, RULE, feature_keys, partitions, sha256


def test_development_sample_excludes_reserved_rows_and_outcomes(tmp_path):
    values = np.tile(np.arange(200, dtype=float), 2)
    features = {column: values for column in FEATURES}
    folds = partitions(feature_keys(pa.record_batch(features)))
    reserved = folds == FINAL_TEST
    assert reserved.any()
    membership = tmp_path / "folds.u8"
    membership.write_bytes(folds.tobytes())
    manifest = tmp_path / "split.json"
    source = tmp_path / "data.parquet"
    samples = []

    for label in (0, 1):
        visit = np.where(reserved, label, 1).astype(np.uint8)
        treatment = np.where(reserved, 1 - label, np.arange(len(folds)) % 2).astype(np.uint8)
        pq.write_table(pa.table({**features, "visit": visit, "treatment": treatment}), source, row_group_size=17)
        manifest.write_text(json.dumps({
            "rule": RULE, "features": FEATURES, "total_rows": len(folds),
            "membership_file": membership.name, "membership_sha256": sha256(membership),
            "parquet_sha256": sha256(source),
        }), encoding="utf-8")
        samples.append(load_development(source, manifest, sample_divisor=2))

    for first, second in zip(*samples):
        np.testing.assert_array_equal(first, second)
    _, _, _, sample_folds, row_ids = samples[0]
    assert len(row_ids) > 0
    assert not reserved[row_ids].any()
    np.testing.assert_array_equal(sample_folds, folds[row_ids])

    content = json.loads(manifest.read_text(encoding="utf-8"))
    content["parquet_sha256"] = "0" * 64
    manifest.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(ValueError, match="Parquet SHA-256"):
        load_development(source, manifest, sample_divisor=2)


def test_ties_order_the_same_rows_after_reordering_input():
    ids = np.arange(100, dtype=np.uint64)
    score = (ids % 3).astype(float)
    order = top_order(score, ids)
    reversed_order = top_order(score[::-1], ids[::-1])
    np.testing.assert_array_equal(ids[order], ids[::-1][reversed_order])
    assert (score[order[:20]] == 2).all()
