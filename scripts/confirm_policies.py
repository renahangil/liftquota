"""Evaluate the approved LiftQuota candidates on the reserved fold."""

import argparse
import json
import platform
from datetime import datetime
from hashlib import sha256 as digest
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from time import perf_counter
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import psutil
import pyarrow as pa
import pyarrow.parquet as pq
from threadpoolctl import threadpool_limits

from scripts import develop_policies as development
from scripts.validate_criteo import BATCH_SIZE, FEATURES, FINAL_TEST, RULE, feature_keys, mix, partitions, sha256


def verified_json(path, expected):
    content = path.read_bytes()
    if digest(content).hexdigest() != expected:
        raise ValueError(f"Unexpected SHA-256 for {path.name}")
    return json.loads(content)


def rank_policies(ids, propensity, uplift):
    # Bitwise complement reverses the full unsigned order, including a hash of zero.
    random_order = np.argsort(~mix(ids ^ development.RANDOM_POLICY_SEED))
    return {
        "random": random_order,
        "propensity": development.top_order(propensity, ids),
        "uplift": development.top_order(uplift, ids),
    }


def observed(visit, treatment):
    counts = np.bincount(2 * treatment + visit, minlength=4).reshape(2, 2)
    return {
        arm: {
            "rows": int(no_visit + visits),
            "visits": int(visits),
            "visit_rate": float(visits / (no_visit + visits)) if no_visit + visits else None,
        }
        for arm, (no_visit, visits) in zip(("control", "treated"), counts)
    }


def score_reserved(parquet, membership, final_rows, propensity, uplift):
    y = np.empty(final_rows, dtype=np.uint8)
    arm = np.empty_like(y)
    ids = np.empty(final_rows, dtype=np.uint64)
    p = np.empty(final_rows)
    t = np.empty((final_rows, 2))
    source_offset = target_offset = 0
    columns = [*FEATURES, "visit", "treatment"]

    with membership.open("rb") as stream, threadpool_limits(limits=2):
        for batch in parquet.iter_batches(columns=columns, batch_size=BATCH_SIZE, use_threads=False):
            folds = np.frombuffer(stream.read(batch.num_rows), dtype=np.uint8)
            if len(folds) != batch.num_rows or np.any(folds > FINAL_TEST):
                raise ValueError("Invalid fold membership")
            eligible = np.flatnonzero(folds == FINAL_TEST)
            if not len(eligible):
                source_offset += batch.num_rows
                continue
            test = batch.take(pa.array(eligible))
            if not np.all(partitions(feature_keys(test)) == FINAL_TEST):
                raise ValueError("Reserved covariates disagree with frozen membership")
            target_end = target_offset + len(eligible)
            if target_end > final_rows:
                raise ValueError("Reserved cohort exceeds the frozen size")
            destination = slice(target_offset, target_end)
            x = np.column_stack([test[name].to_numpy() for name in FEATURES])
            p[destination] = propensity.predict_proba(x)[:, 1]
            t[destination] = development.predict_arms(uplift, x)
            ids[destination] = source_offset + eligible
            y[destination] = test["visit"].to_numpy()
            arm[destination] = test["treatment"].to_numpy()
            source_offset += batch.num_rows
            target_offset = target_end
    if target_offset != final_rows or np.any(y > 1) or np.any(arm > 1):
        raise ValueError("Reserved cohort size or binary domain differs from the contract")
    if not all(np.all(np.isfinite(values) & (values >= 0) & (values <= 1)) for values in (p, t)):
        raise ValueError("Models returned invalid probabilities")
    return ids, y, arm, p, t


def summarize(ids, y, arm, p, t):
    orders = rank_policies(ids, p, t[:, 1] - t[:, 0])
    quotas = {}
    previous = 0
    for quota in (*development.QUOTAS, 100):
        size = len(ids) * quota // 100
        selected = {name: order[:size] for name, order in orders.items()}
        overlaps = {}
        if quota < 100:
            for (first, first_rows), (second, second_rows) in combinations(selected.items(), 2):
                shared = len(np.intersect1d(first_rows, second_rows, assume_unique=True))
                overlaps[f"{first}_vs_{second}"] = {"rows": shared, "fraction_of_selection": shared / size if size else None}
        quotas[quota] = {
            "selected_per_policy": size,
            "policies": {
                name: {
                    "selected": observed(y[rows], arm[rows]),
                    "rank_band": observed(y[rows[previous:]], arm[rows[previous:]]),
                }
                for name, rows in selected.items()
            },
            "overlaps": overlaps,
        }
        previous = size
    control, treated = arm == 0, arm == 1
    return {
        "eligible_rows": len(ids),
        "observed_arms": observed(y, arm),
        "quotas": quotas,
        "reliability_bin_edges": development.RELIABILITY_EDGES,
        "probability_metrics": {
            "propensity": {"treated": development.visit_metrics(y[treated], p[treated])},
            "uplift_t_learner": {
                "control": development.visit_metrics(y[control], t[control, 0]),
                "treated": development.visit_metrics(y[treated], t[treated, 1]),
            },
        },
    }


def expected_final_arms(ingestion, split):
    return {
        name: {
            metric: ingestion["counts"]["by_arm"][index][metric]
            - sum(fold["arms"][index][metric] for fold in split["development_by_fold"])
            for metric in ("rows", "visits")
        }
        for index, name in enumerate(("control", "treated"))
    }


def confirm(source, split_path, candidates_path, approved_hash, output):
    started = perf_counter()
    if output.exists():
        raise FileExistsError(output)
    candidates = verified_json(candidates_path, approved_hash)
    split = verified_json(split_path, candidates["split_manifest_sha256"])
    ingestion = verified_json(source.with_name("manifest.json"), split["ingestion_manifest_sha256"])
    membership = split_path.with_name(split["membership_file"])
    specification = candidates["confirmation"]
    if (split["rule"] != RULE or tuple(split["features"]) != FEATURES
            or tuple(candidates["features"]) != FEATURES or candidates["outcome"] != "visit"
            or candidates["positive_class"] != 1 or candidates["calibrator"] != "raw"
            or specification["fold"] != FINAL_TEST or tuple(candidates["quota_percent"]) != development.QUOTAS
            or tuple(specification["reliability_bin_edges"]) != development.RELIABILITY_EDGES
            or candidates["tie_break"]["seed"] != development.TIE_SEED
            or candidates["policies"]["random"]["seed"] != development.RANDOM_POLICY_SEED):
        raise ValueError("Candidate or split configuration differs from the confirmation contract")
    packages = {name: version(name) for name in candidates["packages"]}
    if packages != candidates["packages"] or platform.python_version() != candidates["python"]:
        raise ValueError("Runtime versions differ from the frozen candidate environment")
    if sha256(source) != split["parquet_sha256"] or sha256(membership) != split["membership_sha256"]:
        raise ValueError("Parquet or membership SHA-256 differs from the frozen split")
    parquet = pq.ParquetFile(source)
    if parquet.metadata.num_rows != split["total_rows"] or membership.stat().st_size != split["total_rows"]:
        raise ValueError("Parquet and membership sizes differ from the frozen split")
    model_paths = []
    for name in ("propensity", "uplift"):
        artifact = candidates["policies"][name]
        model_path = candidates_path.with_name(artifact["artifact"])
        if sha256(model_path) != artifact["sha256"]:
            raise ValueError(f"Unexpected SHA-256 for {model_path.name}")
        model_paths.append(model_path)
    propensity, uplift = (joblib.load(path) for path in model_paths)
    if not np.array_equal(propensity.classes_, [0, 1]):
        raise ValueError("Logistic model class order differs from the contract")

    provenance = {
        "opened_at": datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(),
        "approval": "Renahan Gil, Phase 4 gate, 2026-12-10",
        "fold": FINAL_TEST,
        "methodology": candidates["methodology"],
        "candidate_manifest_sha256": approved_hash,
        "split_manifest_sha256": candidates["split_manifest_sha256"],
        "parquet_sha256": split["parquet_sha256"],
        "ingestion_manifest_sha256": split["ingestion_manifest_sha256"],
        "membership_sha256": split["membership_sha256"],
        "model_sha256": {name: candidates["policies"][name]["sha256"] for name in ("propensity", "uplift")},
        "confirmation_code_sha256": sha256(Path(__file__)),
        "python": platform.python_version(),
        "packages": {**packages, "joblib": version("joblib"), "threadpoolctl": version("threadpoolctl")},
        "ram_available_at_open_bytes": psutil.virtual_memory().available,
        "scope": specification["reporting_scope"],
    }
    output.mkdir()
    (output / "fold-opening.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    results = summarize(*score_reserved(parquet, membership, split["final_test_rows"], propensity, uplift))
    expected = expected_final_arms(ingestion, split)
    for name, metrics in expected.items():
        if any(results["observed_arms"][name][metric] != value for metric, value in metrics.items()):
            raise ValueError("Reserved counts differ from independent ingestion minus development totals")
    results["ingestion_minus_development"] = expected
    results["elapsed_seconds"] = perf_counter() - started
    results["run"] = provenance
    staged = output / ".confirmation.json"
    staged.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    staged.replace(output / "confirmation.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", type=Path, required=True)
    parser.add_argument("--split", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    confirm(arguments.parquet, arguments.split, arguments.candidates, arguments.approved_manifest_sha256, arguments.output)


if __name__ == "__main__":
    main()
