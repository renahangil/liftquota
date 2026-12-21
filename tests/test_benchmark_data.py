import psycopg
import pytest

import benchmark_data


def test_pooler_connection_verifies_hostname_with_supabase_ca(monkeypatch):
    def connect(dsn, **options):
        assert options["sslmode"] == "verify-full"
        assert options["sslrootcert"] == str(benchmark_data.SUPABASE_CA)
        assert benchmark_data.SUPABASE_CA.read_bytes().startswith(b"-----BEGIN CERTIFICATE-----")
        raise psycopg.OperationalError("stop before network access")

    monkeypatch.setattr(benchmark_data.psycopg, "connect", connect)
    with pytest.raises(psycopg.OperationalError, match="stop before network access"):
        benchmark_data.database_benchmark("example-dsn", benchmark_data.release_manifest())


@pytest.mark.parametrize("scenario", ["matching", "empty", "changed", "unavailable"])
def test_database_is_only_used_when_complete_and_equal_to_the_release(monkeypatch, scenario):
    packaged = benchmark_data.packaged_benchmark(benchmark_data.release_manifest())

    def query(dsn, manifest, *, sslmode):
        assert dsn == "example-dsn"
        assert sslmode == "verify-full"
        assert manifest["version"] == "0.3.0"
        assert benchmark_data.benchmark_version(manifest) == "0.2.0"
        if scenario == "unavailable":
            raise psycopg.OperationalError("test database unavailable")
        if scenario == "empty":
            return []
        if scenario == "changed":
            return [dict(packaged[0], visits=0), *packaged[1:]]
        return list(reversed(packaged))

    monkeypatch.setattr(benchmark_data, "database_benchmark", query)
    records, source = benchmark_data.load_benchmark("example-dsn")
    assert source == ("database" if scenario == "matching" else "fallback")
    assert sorted(records, key=benchmark_data.record_key) == sorted(packaged, key=benchmark_data.record_key)
