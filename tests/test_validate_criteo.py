"""Synthetic regressions for grouped splitting and final-test isolation."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from scripts.validate_criteo import FEATURES, FINAL_TEST, feature_keys, freeze, partitions, sha256


class CriteoPartitionsTest(TestCase):
    def test_treatment_and_labels_cannot_move_feature_families_or_expose_test_labels(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            n = 250
            values = np.tile(np.arange(n, dtype=float), 2)
            values[n] = -0.0
            features = {name: values for name in FEATURES}
            keys = feature_keys(pa.record_batch(features))
            np.testing.assert_array_equal(keys[:n], keys[n:])
            expected = partitions(keys)
            reserved = expected == FINAL_TEST
            arm = np.repeat([0, 1], n).astype("uint8")
            visit = np.ones(2 * n, dtype="uint8")
            conversion = np.zeros(2 * n, dtype="uint8")

            results = []
            for run in range(2):
                if run:
                    arm[reserved] ^= 1
                    visit[reserved] = 0
                    conversion[reserved] = 1
                source = root / "criteo.parquet"
                pq.write_table(
                    pa.table({**features, "treatment": arm, "visit": visit, "conversion": conversion}),
                    source,
                    row_group_size=11,
                )
                manifest = root / "ingestion.json"
                manifest.write_text(
                    json.dumps({"parquet_sha256": sha256(source), "counts": {"parquet": 2 * n}}),
                    encoding="utf-8",
                )
                output = root / f"result-{run}"
                freeze(manifest, output)
                results.append(json.loads((output / "manifest.json").read_text(encoding="utf-8")))
                self.assertEqual(results[-1]["final_test_rows"], int(reserved.sum()))
                np.testing.assert_array_equal(
                    np.fromfile(output / "partition-by-row.u8", dtype="uint8"), expected
                )

            for field in ("membership_sha256", "development_by_fold", "development_group_support"):
                self.assertEqual(results[0][field], results[1][field])

    def test_rejects_input_that_does_not_match_the_ingestion_manifest(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "criteo.parquet").write_bytes(b"changed")
            manifest = root / "ingestion.json"
            manifest.write_text(json.dumps({"parquet_sha256": "0" * 64}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                freeze(manifest, root / "result")
            self.assertFalse((root / "result").exists())
