"""Freeze Criteo v2.1 partitions and audit the development cohort offline."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pyarrow.parquet as pq


FEATURES = tuple(f"f{i}" for i in range(12))
DEVELOPMENT_FOLDS = 5
FINAL_TEST = 5
RULE = "liftquota-criteo-feature-hash-v1"
SEED = 0x4C69667451756F74
BATCH_SIZE = 65_536


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def mix(values):
    """SplitMix64 finalizer with unsigned arithmetic."""
    values = (values ^ (values >> 30)) * np.uint64(0xBF58476D1CE4E5B9)
    values = (values ^ (values >> 27)) * np.uint64(0x94D049BB133111EB)
    return values ^ (values >> 31)


def feature_keys(batch):
    keys = np.full(batch.num_rows, SEED, dtype=np.uint64)
    for name in FEATURES:
        values = batch[name].to_numpy()
        if not np.isfinite(values).all():
            raise ValueError(f"{name} contains missing or non-finite values")
        # Canonicalize signed zero so numerically equal vectors share a fold.
        bits = np.where(values == 0.0, 0.0, values).view(np.uint64)
        keys = mix(keys ^ bits)
    # Leave one bit free to encode the observed arm during the support audit.
    return keys >> 1


def partitions(keys):
    slot = keys % 25
    return np.where(slot < 5, FINAL_TEST, slot % DEVELOPMENT_FOLDS).astype("uint8")


def audit_groups(codes):
    codes.sort()
    keys = codes >> 1
    starts = np.flatnonzero(np.r_[True, keys[1:] != keys[:-1]])
    ends = np.r_[starts[1:], len(codes)]
    sizes = ends - starts
    both_arms = (codes[starts] & 1) != (codes[ends - 1] & 1)
    frequent = sizes >= 20
    frequent_both = frequent & both_arms
    return {
        "size_unit": "rows sharing a 63-bit hash of all 12 covariates",
        "groups": int(len(starts)),
        "groups_with_multiple_rows": int(np.count_nonzero(sizes > 1)),
        "rows_in_groups_with_multiple_rows": int(sizes[sizes > 1].sum()),
        "groups_with_both_arms": int(both_arms.sum()),
        "rows_in_groups_with_both_arms": int(sizes[both_arms].sum()),
        "groups_with_at_least_20_rows": int(frequent.sum()),
        "rows_in_groups_with_at_least_20_rows": int(sizes[frequent].sum()),
        "groups_with_at_least_20_rows_and_both_arms": int(frequent_both.sum()),
        "rows_in_groups_with_at_least_20_rows_and_both_arms": int(sizes[frequent_both].sum()),
    }


def freeze(manifest_path, output):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source = manifest_path.with_name("criteo.parquet")
    if sha256(source) != manifest["parquet_sha256"]:
        raise ValueError("Parquet SHA-256 differs from the approved ingestion manifest")
    parquet = pq.ParquetFile(source)
    row_count = parquet.metadata.num_rows
    if row_count != manifest["counts"]["parquet"]:
        raise ValueError("Parquet row count differs from the approved ingestion manifest")

    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".criteo-partitions-", dir=output.parent) as temporary:
        staged = Path(temporary) / "result"
        staged.mkdir()
        membership = staged / "partition-by-row.u8"
        counts = np.zeros(FINAL_TEST + 1, dtype=np.int64)
        with membership.open("wb") as stream:
            for batch in parquet.iter_batches(batch_size=BATCH_SIZE, columns=FEATURES):
                fold = partitions(feature_keys(batch))
                stream.write(fold.tobytes())
                counts += np.bincount(fold, minlength=FINAL_TEST + 1)
        if counts.sum() != row_count or not counts.all():
            raise ValueError("Partitions did not cover all source rows or a partition was empty")

        # Read membership in Parquet physical row order, then filter out the
        # reserved test inside Arrow before inspecting any labels.
        development = np.empty(int(counts[:FINAL_TEST].sum()), dtype=np.uint64)
        by_fold = np.zeros((DEVELOPMENT_FOLDS, 2, 3), dtype=np.int64)
        position = 0
        with membership.open("rb") as stream:
            columns = [*FEATURES, "treatment", "visit", "conversion"]
            for batch in parquet.iter_batches(batch_size=BATCH_SIZE, columns=columns):
                fold = np.frombuffer(stream.read(batch.num_rows), dtype="uint8")
                keep = fold != FINAL_TEST
                retained = batch.filter(keep)
                fold = fold[keep]
                arm = retained["treatment"].to_numpy()
                visits = retained["visit"].to_numpy()
                conversions = retained["conversion"].to_numpy()
                group = feature_keys(retained)
                if not np.array_equal(partitions(group), fold):
                    raise ValueError("Stored development fold differs from its covariate hash")
                stop = position + len(arm)
                development[position:stop] = (group << 1) | arm
                position = stop
                for i in range(DEVELOPMENT_FOLDS):
                    for j in (0, 1):
                        mask = (fold == i) & (arm == j)
                        by_fold[i, j] += (
                            mask.sum(),
                            visits[mask].sum(dtype=np.int64),
                            conversions[mask].sum(dtype=np.int64),
                        )
            if stream.read(1) or position != len(development):
                raise ValueError("Development audit did not reconcile to the partition file")
        if not (by_fold[:, :, 1] > 0).all() or not np.array_equal(
            by_fold[:, :, 0].sum(axis=1), counts[:FINAL_TEST]
        ):
            raise ValueError("One or more development folds lack visit support or did not reconcile")

        report = {
            "rule": RULE,
            "seed_hex": f"{SEED:016x}",
            "parquet_sha256": manifest["parquet_sha256"],
            "ingestion_manifest_sha256": sha256(manifest_path),
            "membership_file": membership.name,
            "membership_sha256": sha256(membership),
            "membership_encoding": "uint8 in Parquet physical row order, 0-4 development, 5 final test",
            "features": FEATURES,
            "development_by_fold": [
                {
                    "fold": i,
                    "arms": [
                        {"treatment": j, **dict(zip(("rows", "visits", "conversions"), map(int, by_fold[i, j])))}
                        for j in (0, 1)
                    ],
                }
                for i in range(DEVELOPMENT_FOLDS)
            ],
            "development_group_support": audit_groups(development),
            "final_test_rows": int(counts[FINAL_TEST]),
            "total_rows": row_count,
        }
        (staged / "manifest.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        staged.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ingestion_manifest", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    freeze(args.ingestion_manifest, args.output_directory)
    print(args.output_directory / "manifest.json")


if __name__ == "__main__":
    main()
