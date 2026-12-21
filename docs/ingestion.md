# Criteo v2.1 ingestion

Run the offline ingestion with Python 3.13 and a DuckDB CLI. The tested local Docker image is `duckdb:1.5.6-ivybridge`. The container uses the existing image with networking disabled. Keep the compressed source, database, Parquet and audit evidence in a dedicated directory outside the clone.

Download `criteo-research-uplift-v2.1.csv.gz` from the Criteo publisher account. The ingestion checks the published SHA-256 and the 13,979,592 data records in the erratum before invoking DuckDB. The source is CC BY-NC-SA 4.0. [Published file and checksum](https://huggingface.co/datasets/criteo/criteo-uplift/blob/8281178/criteo-research-uplift-v2.1.csv.gz) · [Criteo erratum and license](https://ailab.criteo.com/criteo-uplift-prediction-dataset/)

```powershell
$py = Join-Path $env:USERPROFILE 'venv-PYTHON313\Scripts\python.exe'
$data = Join-Path $env:USERPROFILE 'Documents\LiftQuota-data'
$source = Join-Path $data 'criteo-research-uplift-v2.1.csv.gz'
& $py scripts/ingest_criteo.py $source $data --docker-image duckdb:1.5.6-ivybridge
```

For a native CLI on the path, omit `--docker-image`. Each successful invocation prints the path to its own `manifest.json`. DuckDB uses a 640 MB query memory limit and two threads. Temporary query data spills inside the disposable container or into the staging directory when running the native CLI.

- Review the source hash, row reconciliation, column types, counts by arm and events in `manifest.json`. The arm counts and sums of DuckDB row hashes are compared with a fresh Parquet read. Compare `source` and `counts` across runs for reproducibility on the same DuckDB version.
- Review `sample.json` for up to five records per treatment arm. `csv_exceptions.json` lists up to 20 parser error locations. `domain_exceptions.json` lists up to 20 combinations of invalid fields ranked by affected records. The manifest provides total counts. Column counts can overlap when a row has multiple invalid fields.
- Numeric features must be finite and present. Treatment, visit, conversion and exposure must each be 0 or 1. The export retains equal typed rows and records the number of groups and rows beyond the first in each group. Equality across the released columns cannot establish repeated users. Conversions without a visit and exposures in the control arm are available for review through the arm counts.

The GitHub check uses synthetic CSVs with both treatment arms, valid duplicate rows, and deliberately invalid rows. It installs the pinned DuckDB CLI and the dependencies from `requirements-ml.txt` to run the ingestion and policy tests. The app uses `requirements.txt`.

## Human approval for confirmation

Freeze the candidates with `python -m scripts.freeze_policy_candidates PARQUET SPLIT EXPERIMENT OUTPUT`.
The experiment ID is `sha256:` followed by the SHA-256 of the exact development report bytes. Review the frozen candidate manifest and record a fresh decision before each newly approved experiment or candidate revision.

The approval record uses schema `1.0`. The values below illustrate the format.

```json
{
  "schema_version": "1.0",
  "experiment_id": "sha256:<development-report-sha256>",
  "candidate_manifest_sha256": "<frozen-manifest-sha256>",
  "decision": "approved",
  "reviewer": "<authorized-reviewer-account-id>",
  "approved_at": "2025-01-01T12:00:00Z",
  "decision_reference": "<link-to-the-owner's-explicit-decision>"
}
```

Give the runner read access to an approval registry maintained independently by the project owner. Keep the registry outside the experiment inputs and give write access only to the owner or authorized custodians. Configure the registry path in the trusted runner configuration. The owner checks the reviewer identity, the decision reference and the two approved digests before entering the exact approval record hash. A writable copy supplied with the candidates provides no authorization.

```json
{
  "schema_version": "1.0",
  "approvals": {
    "<approval-record-sha256>": "<authorized-reviewer-account-id>"
  }
}
```

```text
python -m scripts.confirm_policies --parquet PARQUET --split SPLIT --candidates CANDIDATES --experiment EXPERIMENT --approval APPROVAL --approval-registry TRUSTED_REGISTRY --output NEW_DIRECTORY
```

The runner validates the approval and checks the development report before opening the reserved Parquet. The opening record and final report contain the same approval, experiment, candidate, split and model provenance. Use a new output directory for every run. Historical outputs remain readable, including reports whose approval field is text. Preserve the owner registry and approval evidence with the run records.

## Model environment

The development report captures the installed Python and package versions, including `joblib` and `threadpoolctl`. Freezing independently captures the refit environment, requires an exact match before loading development data, and writes the observed versions into the candidate manifest. Confirmation checks both records against its own environment before opening the reserved Parquet or deserializing models.

For a new run based on artifacts predating serialization metadata, generate a development report with the updated code, freeze the candidates in the same environment and obtain approval for the new manifest. The historical reports and published aggregates remain available for audit.
