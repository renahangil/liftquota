# LiftQuota 0.3.0 app release

LiftQuota 0.3.0 adds a recorded human approval and model environment checks to the offline confirmation workflow. This release packages the benchmark Parquet from 0.2.0. Its manifest uses `version` for the app release and `benchmark_version` for the data already published to PostgreSQL.

`criteo-holdout.parquet` contains descriptive aggregate counts from fold 5 of the corrected Criteo Uplift Modeling Dataset v2.1, published by Criteo AI Lab. LiftQuota aggregated the holdout by assignment arm, policy and fixed reach quota, and counted shared rows for policy pairs. The aggregate is distributed for noncommercial use under CC BY-NC-SA 4.0. Cite Diemert, Betlei, Renaudin and Amini, *A Large Scale Benchmark for Uplift Modeling*, AdKDD & TargetAd, 2018. [Dataset and citation](https://ailab.criteo.com/criteo-uplift-prediction-dataset/) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

`synthetic.json` supplies independent hypothetical defaults for the cost and ROI simulator. The app code is covered by the repository's [GPL-3.0-only license](../LICENSE).

To reproduce the release from the approved local report, run `python scripts/build_release.py <confirmation.json> release --version 0.3.0 --benchmark-version 0.2.0` with the app dependencies installed. The release manifest records the source report and file hashes and the runtime versions used to build it. [Run the PostgreSQL integration tests](../docs/database-integration.md) · [Load and verify the benchmark in PostgreSQL](../docs/operacao-benchmark.md)
