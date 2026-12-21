"""Evaluate LiftQuota policy candidates on development folds only."""

import argparse
import json
import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
import psutil
import pyarrow as pa
import pyarrow.parquet as pq
from metalearners import TLearner
from scipy.special import expit, logit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from scripts.validate_criteo import BATCH_SIZE, FEATURES, FINAL_TEST, RULE, feature_keys, mix, partitions, sha256


SEED = 20261210
TIE_SEED = SEED + 1
RANDOM_POLICY_SEED = SEED + 2
QUOTAS = (5, 10, 20)
RELIABILITY_EDGES = (0.02, 0.05, 0.10, 0.20, 0.50)


def load_development(source, manifest_path, sample_divisor):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    membership = manifest_path.with_name(manifest["membership_file"])
    if manifest["rule"] != RULE or tuple(manifest["features"]) != FEATURES:
        raise ValueError("Unexpected split or feature contract")
    if sha256(source) != manifest["parquet_sha256"]:
        raise ValueError("Parquet SHA-256 differs from the frozen split")
    if sha256(membership) != manifest["membership_sha256"]:
        raise ValueError("Membership SHA-256 differs from the frozen split")
    parquet = pq.ParquetFile(source)
    rows = parquet.metadata.num_rows
    if rows != manifest["total_rows"] or membership.stat().st_size != rows:
        raise ValueError("Parquet and split row counts differ")

    features, visits, arms, folds, ids = [], [], [], [], []
    offset = 0
    with membership.open("rb") as stream:
        columns = [*FEATURES, "visit", "treatment"]
        for batch in parquet.iter_batches(columns=columns, batch_size=BATCH_SIZE, use_threads=False):
            count = batch.num_rows
            membership_batch = np.frombuffer(stream.read(count), dtype=np.uint8)
            if np.any(membership_batch > FINAL_TEST):
                raise ValueError("Unknown fold in the membership file")
            row_ids = np.arange(offset, offset + count, dtype=np.uint64)
            offset += count
            # Sample without replacement, independently of treatment, outcomes and covariates.
            keep = (membership_batch < FINAL_TEST) & (mix(row_ids ^ SEED) % sample_divisor == 0)
            # Keep reserved rows out of the sample before extracting any labels.
            development = batch.filter(pa.array(keep))
            selected_folds = membership_batch[keep]
            if not np.array_equal(partitions(feature_keys(development)), selected_folds):
                raise ValueError("Sampled features disagree with the frozen fold membership")
            features.append(np.column_stack([development[name].to_numpy() for name in FEATURES]))
            visits.append(development["visit"].to_numpy())
            arms.append(development["treatment"].to_numpy())
            folds.append(selected_folds)
            ids.append(row_ids[keep])

    return tuple(np.concatenate(parts) for parts in (features, visits, arms, folds, ids))


class ScaledLogistic(Pipeline):
    _estimator_type = "classifier"

    def __init__(self):
        super().__init__([("scale", StandardScaler()), ("visit", LogisticRegression(C=1.0, max_iter=300))])


HISTOGRAM_PARAMETERS = {
    "max_iter": 60, "max_leaf_nodes": 15, "min_samples_leaf": 100,
    "learning_rate": 0.1, "early_stopping": False, "random_state": SEED,
}


def fit_learner(factory, x, y, arm):
    # Outer folds already handle validation. T-Learner needs only the full fit per arm.
    model = TLearner(
        is_classification=True, n_variants=2, nuisance_model_factory=factory,
        nuisance_model_params=HISTOGRAM_PARAMETERS if factory is HistGradientBoostingClassifier else None,
        n_folds=1, random_state=SEED,
    )
    return model.fit(x, y, arm)


def predict_arms(model, x):
    return model.predict_conditional_average_outcomes(x, is_oos=True)[:, :, 1]


def held_out_calibration(train, y_train, arm_train, evaluation):
    methods = {"raw": evaluation, "sigmoid": np.empty_like(evaluation), "isotonic": np.empty_like(evaluation)}
    for arm in (0, 1):
        observed = arm_train == arm
        train_prob = train[observed, arm]
        score = evaluation[:, arm]
        train_logit = logit(np.clip(train_prob, 1e-8, 1 - 1e-8))[:, None]
        score_logit = logit(np.clip(score, 1e-8, 1 - 1e-8))[:, None]
        sigmoid = LogisticRegression().fit(train_logit, y_train[observed])
        methods["sigmoid"][:, arm] = sigmoid.predict_proba(score_logit)[:, 1]
        isotonic = IsotonicRegression(out_of_bounds="clip").fit(train_prob, y_train[observed])
        methods["isotonic"][:, arm] = isotonic.predict(score)
    return methods


def visit_metrics(y, p):
    bucket = np.digitize(p, RELIABILITY_EDGES)
    reliability = []
    for index in range(len(RELIABILITY_EDGES) + 1):
        mask = bucket == index
        if mask.any():
            reliability.append({
                "bin": index, "rows": int(mask.sum()), "visits": int(y[mask].sum()),
                "mean_prediction": float(p[mask].mean()),
            })
    return {
        "rows": len(y), "visits": int(y.sum()), "brier": brier_score_loss(y, p),
        "log_loss": log_loss(y, p), "average_precision": average_precision_score(y, p),
        "roc_auc": roc_auc_score(y, p), "reliability": reliability,
    }


def top_order(score, ids):
    return np.lexsort((ids, mix(ids ^ TIE_SEED), -score))


def quota_results(scores, ids, y, arm):
    orders = {name: top_order(score, ids) for name, score in scores.items()}
    results = {}
    for quota in QUOTAS:
        size = len(ids) * quota // 100
        selected = {name: order[:size] for name, order in orders.items()}
        results[quota] = {}
        for name, rows in selected.items():
            support = []
            for value in (0, 1):
                observed = rows[arm[rows] == value]
                support.append({"rows": len(observed), "visits": int(y[observed].sum())})
            results[quota][name] = {
                "selected": size, "observed_arms": support,
                "overlap_with_propensity": len(np.intersect1d(rows, selected["propensity"])),
                "overlap_with_random": len(np.intersect1d(rows, selected["random"])),
            }
    return results


def synthetic_checks():
    rng = np.random.default_rng(SEED)
    x = rng.normal(size=(60_000, len(FEATURES)))
    arm = rng.integers(0, 2, len(x))
    base = expit(-2.2 + 0.5 * x[:, 1])
    high_effect = (x[:, 0] > 0).astype(float) * 0.12
    results = {}
    for name, effect in {"null": np.zeros(len(x)), "heterogeneous": high_effect}.items():
        y = (rng.random(len(x)) < base + arm * effect).astype(np.uint8)
        cut = 45_000
        model = fit_learner(HistGradientBoostingClassifier, x[:cut], y[:cut], arm[:cut])
        prediction = model.predict(x[cut:], is_oos=True)[:, 0, 1]
        actual = effect[cut:]
        top = top_order(prediction, np.arange(len(actual), dtype=np.uint64))[: len(actual) // 10]
        paired = x[cut:cut + 2].copy()
        paired[1] = paired[0]
        paired[:, 0] = [-1.0, 1.0]
        pair_score = model.predict(paired, is_oos=True)[:, 0, 1]
        results[name] = {
            "mean_prediction": float(prediction.mean()), "true_mean_effect": float(actual.mean()),
            "true_effect_at_10_percent": float(actual[top].mean()), "paired_scores": pair_score.tolist(),
        }
    if abs(results["null"]["mean_prediction"]) > 0.02:
        raise RuntimeError("Synthetic null check failed")
    heterogeneous = results["heterogeneous"]
    if heterogeneous["true_effect_at_10_percent"] < 0.10 or np.diff(heterogeneous["paired_scores"])[0] <= 0:
        raise RuntimeError("Synthetic heterogeneous effect check failed")
    return results


def evaluate(x, y, arm, fold, ids):
    experiments = []
    for holdout in range(FINAL_TEST):
        evaluation = fold == holdout
        calibration = fold == (holdout + 1) % FINAL_TEST
        training = ~(evaluation | calibration)
        truth, observed, row_ids = y[evaluation], arm[evaluation], ids[evaluation]
        scores = {"random": mix(row_ids ^ RANDOM_POLICY_SEED).astype(float)}
        metrics = {}
        for name, factory in (("logistic", ScaledLogistic), ("histogram_boosting", HistGradientBoostingClassifier)):
            started = perf_counter()
            model = fit_learner(factory, x[training], y[training], arm[training])
            raw = predict_arms(model, x[evaluation])
            curves = held_out_calibration(
                predict_arms(model, x[calibration]), y[calibration], arm[calibration], raw,
            )
            metrics[name] = {
                "seconds": round(perf_counter() - started, 3),
                "calibration": {
                    name: [visit_metrics(truth[observed == a], p[observed == a, a]) for a in (0, 1)]
                    for name, p in curves.items()
                },
            }
            if factory is ScaledLogistic:
                scores["propensity"] = raw[:, 1]
                scores["uplift_logistic"] = raw[:, 1] - raw[:, 0]
            else:
                scores["uplift"] = raw[:, 1] - raw[:, 0]
        experiments.append({
            "fold": holdout, "calibration_fold": (holdout + 1) % FINAL_TEST,
            "train_rows": int(training.sum()), "models": metrics,
            "descriptive_quotas": quota_results(scores, row_ids, truth, observed),
        })
        print(f"Completed development fold {holdout}", flush=True)
    return experiments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path)
    parser.add_argument("split_manifest", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--sample-divisor", type=int, default=16)
    args = parser.parse_args()
    if args.sample_divisor < 1:
        parser.error("--sample-divisor must be positive")
    started = perf_counter()
    available = psutil.virtual_memory().available
    with threadpool_limits(limits=2):
        synthetic = synthetic_checks()
        sample = load_development(args.parquet, args.split_manifest, args.sample_divisor)
        print(f"Sampled {len(sample[0]):,} development rows", flush=True)
        experiments = evaluate(*sample)
    report = {
        "methodology": "ML-E2E-001-V1.5", "seed": SEED,
        "split_manifest_sha256": sha256(args.split_manifest), "code_sha256": sha256(Path(__file__)),
        "python": platform.python_version(),
        "packages": {name: version(name) for name in ("metalearners", "polars", "numpy", "scipy", "scikit-learn", "pyarrow", "psutil")},
        "sample_divisor": args.sample_divisor, "development_rows": len(sample[0]),
        "seconds": round(perf_counter() - started, 3), "available_bytes_at_start": available,
        "process_memory_at_end_bytes": psutil.Process().memory_info().rss,
        "peak_working_set_bytes": getattr(psutil.Process().memory_info(), "peak_wset", None),
        "reliability_bin_edges": RELIABILITY_EDGES, "synthetic": synthetic, "folds": experiments,
    }
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
