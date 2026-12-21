"""Build the LiftQuota app release from the approved, local Phase 5 report."""

from argparse import ArgumentParser
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform

import pyarrow as pa
import pyarrow.parquet as pq


APPROVED_REPORT = "46d3fb6622f790084c656f2df281e063d4973e0f336ebc031d756c9ff1156f1e"
SOURCE = "https://ailab.criteo.com/criteo-uplift-prediction-dataset/"
LICENSE = "https://creativecommons.org/licenses/by-nc-sa/4.0/"


def write_json(path, value):
    path.write_bytes((json.dumps(value, indent=2) + "\n").encode("utf-8"))


def build(report_path, output, release_version, *, benchmark_version=None):
    raw = report_path.read_bytes()
    if sha256(raw).hexdigest() != APPROVED_REPORT:
        raise ValueError("The report hash differs from the approved Phase 5 report.")
    report = json.loads(raw)
    rows = [
        dict(kind="eligible", quota=None, policy=None, other_policy=None,
             arm=arm, rows=data["rows"], visits=data["visits"])
        for arm, data in report["observed_arms"].items()
    ]
    for quota in (5, 10, 20):
        result = report["quotas"][str(quota)]
        for policy, data in result["policies"].items():
            for arm, counts in data["selected"].items():
                rows.append(dict(kind="selected", quota=quota, policy=policy, other_policy=None,
                                 arm=arm, rows=counts["rows"], visits=counts["visits"]))
        for pair, counts in result["overlaps"].items():
            policy, other_policy = pair.split("_vs_")
            rows.append(dict(kind="overlap", quota=quota, policy=policy, other_policy=other_policy,
                             arm=None, rows=counts["rows"], visits=None))

    output.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pylist(rows).replace_schema_metadata({
        "source": SOURCE, "license": LICENSE, "transformation": "Offline holdout counts at fixed quotas",
    })
    pq.write_table(table, output / "criteo-holdout.parquet", compression="zstd")
    write_json(output / "synthetic.json", {
        "eligible": 10_000, "quota": 10, "cost": 0.50,
        "incremental_rate_percent": 5.0, "visit_value": 15.0,
    })
    files = {}
    for name in ("criteo-holdout.parquet", "synthetic.json"):
        payload = (output / name).read_bytes()
        files[name] = {"bytes": len(payload), "sha256": sha256(payload).hexdigest()}
    files["criteo-holdout.parquet"].update(source=SOURCE, license=LICENSE, purpose="noncommercial")
    files["synthetic.json"]["origin"] = "Independent hypothetical inputs"
    write_json(output / "manifest.json", {
        "version": release_version,
        "benchmark_version": benchmark_version or release_version,
        "schema_version": 1,
        "benchmark": {"dataset_version": "2.1", "holdout_fold": report["run"]["fold"],
                      "confirmation_sha256": APPROVED_REPORT},
        "runtime": {"python_tested": platform.python_version(),
                    **{name: version(name) for name in ("streamlit", "plotly", "pyarrow")}},
        "files": files,
    })


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", default="0.3.0")
    parser.add_argument("--benchmark-version", default="0.2.0",
                        help="Version of the approved benchmark being packaged (default: 0.2.0).")
    args = parser.parse_args()
    build(args.report, args.output, args.version, benchmark_version=args.benchmark_version)
