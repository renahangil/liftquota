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
