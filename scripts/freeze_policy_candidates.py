"""Save the LiftQuota candidates proposed for the human validation gate."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from scripts import develop_policies as development
from scripts.confirmation_approval import file_digest
from scripts.model_environment import capture_environment, reconcile_environment
from scripts.validate_criteo import FEATURES, sha256


def freeze_candidates(parquet, split, experiment, output):
    experiment_bytes = experiment.read_bytes()
    report = json.loads(experiment_bytes)
    experiment_sha256 = file_digest(experiment_bytes)
    if report["split_manifest_sha256"] != sha256(split):
        raise ValueError("Split manifest differs from the development report")
    if report["code_sha256"] != sha256(Path(development.__file__)):
        raise ValueError("Development code differs from the development report")
    if output.exists():
        raise FileExistsError(output)
    environment = capture_environment()
    reconcile_environment(report, environment, "development report")

    x, y, arm, _, _ = development.load_development(parquet, split, report["sample_divisor"])
    if len(x) != report["development_rows"]:
        raise ValueError("Refit sample differs from the development report")
    treated = arm == 1
    with threadpool_limits(limits=2):
        propensity = development.ScaledLogistic().fit(x[treated], y[treated])
        uplift = development.fit_learner(HistGradientBoostingClassifier, x, y, arm)
        probe = x[:100]

        with TemporaryDirectory(prefix=".policy-candidates-", dir=output.parent) as temp:
            candidate_dir = Path(temp) / "candidates"
            candidate_dir.mkdir()
            propensity_path = candidate_dir / "propensity.joblib"
            uplift_path = candidate_dir / "uplift.joblib"
            joblib.dump(propensity, propensity_path, compress=3)
            joblib.dump(uplift, uplift_path, compress=3)
            np.testing.assert_array_equal(propensity.predict_proba(probe), joblib.load(propensity_path).predict_proba(probe))
            np.testing.assert_array_equal(
                development.predict_arms(uplift, probe), development.predict_arms(joblib.load(uplift_path), probe),
            )

            classifier = propensity.named_steps["visit"]
            specification = {
                "status": "WAITING HUMAN VALIDATION",
                "methodology": report["methodology"],
                "experiment_id": f"sha256:{experiment_sha256}",
                "experiment_sha256": experiment_sha256,
                "split_manifest_sha256": sha256(split),
                "freeze_code_sha256": sha256(Path(__file__)),
                **environment,
                "training": {"rows": len(x), "treated_rows": int(treated.sum()), "folds": list(range(5)),
                             "sample_divisor": report["sample_divisor"], "sample_seed": development.SEED},
                "features": FEATURES, "outcome": "visit", "positive_class": 1, "calibrator": "raw",
                "policies": {
                    "random": {"score": "SplitMix64 of row index XOR seed, descending", "seed": development.RANDOM_POLICY_SEED},
                    "propensity": {"score": "P(visit=1 | X, treatment=1)", "estimator": "scaled logistic regression",
                                   "C": classifier.C, "max_iter": classifier.max_iter,
                                   "standardized_coefficients": dict(zip(FEATURES, classifier.coef_[0].tolist())),
                                   "intercept": float(classifier.intercept_[0]),
                                   "artifact": propensity_path.name, "sha256": sha256(propensity_path)},
                    "uplift": {"score": "P(visit=1 | X, treatment=1) minus P(visit=1 | X, treatment=0)",
                               "estimator": "T-Learner with histogram gradient boosting per arm",
                               "parameters": development.HISTOGRAM_PARAMETERS,
                               "artifact": uplift_path.name, "sha256": sha256(uplift_path)},
                },
                "quota_percent": development.QUOTAS,
                "quota_rule": "floor(quota * eligible rows / 100); rank the same cohort for every policy",
                "tie_break": {"rule": "ascending SplitMix64 of row index XOR seed, then ascending row index", "seed": development.TIE_SEED},
                "cost": "equal per contact across policies; scenario input only",
                "confirmation": {
                    "fold": 5, "authorization": "pending explicit human approval",
                    "metrics": ["top-quota overlap between rankings", "row counts and visit frequencies by observed arm",
                                "Brier score, log loss, average precision, ROC-AUC and reliability bins by observed arm"],
                    "reliability_bin_edges": development.RELIABILITY_EDGES,
                    "reporting_scope": "descriptive rankings for the released Criteo sample; visit only",
                },
            }
            (candidate_dir / "manifest.json").write_text(json.dumps(specification, indent=2) + "\n", encoding="utf-8")
            candidate_dir.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path)
    parser.add_argument("split_manifest", type=Path)
    parser.add_argument("experiment_report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    freeze_candidates(args.parquet, args.split_manifest, args.experiment_report, args.output)
