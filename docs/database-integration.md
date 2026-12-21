# PostgreSQL integration tests

The tests run the benchmark migration and SQL loader against a disposable PostgreSQL 17 database. They generate a synthetic Parquet and manifest and exercise the same read and reconciliation code used by the app. The suite accepts a local port and uses credentials dedicated to the disposable database. It does not read Streamlit secrets or connect to Supabase.

## Run locally

Install the test dependencies in a Python 3.13 environment:

```sh
python -m pip install -r requirements.txt pytest
```

Start PostgreSQL with Docker. The command prints the container ID and maps PostgreSQL to a free port on loopback:

```sh
docker run --detach --rm --name liftquota-integration -e POSTGRES_USER=liftquota_test_admin -e POSTGRES_PASSWORD=liftquota_test_admin -e POSTGRES_DB=liftquota_integration -p 127.0.0.1::5432 postgres:17
docker exec liftquota-integration pg_isready -h 127.0.0.1 -U liftquota_test_admin -d liftquota_integration
docker port liftquota-integration 5432/tcp
```

Wait for `accepting connections`. Replace the example port below with the mapped port printed by Docker.

```powershell
$env:LIFTQUOTA_POSTGRES_TEST_PORT = '32768'
python -m pytest -q
Remove-Item Env:LIFTQUOTA_POSTGRES_TEST_PORT
docker stop liftquota-integration
```

In Bash, run `LIFTQUOTA_POSTGRES_TEST_PORT=32768 python -m pytest -q`, then stop the container with the same Docker command. Docker removes the container and its anonymous data volume on stop. With the port unset, a normal pytest run skips the PostgreSQL tests. With the port set, connection and migration errors fail the suite. To run just PostgreSQL tests, pass `tests/test_postgres_integration.py` to pytest.

The storage-budget test temporarily writes about 400 MB of synthetic data and PostgreSQL releases that space when the test connection closes. Run one suite at a time per container.

## Coverage

| Scenario | Verification |
| --- | --- |
| T01 | Migration creates the private schema, aggregate table, reader role and RLS policy. |
| T02–T04 | Initial publication stores all rows, repeating it leaves the rows intact and a conflicting hash is rejected. |
| T05–T06 | Integrity constraints reject invalid rows and a failure after writes rolls back the whole load. |
| T07 | The reader can query aggregates and receives permission errors on writes and schema creation. |
| T08–T09 | The app accepts database rows that match the Parquet and falls back on divergence or connection failure. |
| T10 | A real database above the storage limit rejects publication and still serves existing rows. |

GitHub Actions runs the suite with a fresh PostgreSQL 17 service on pull requests into `main` and pushes to `main`.
