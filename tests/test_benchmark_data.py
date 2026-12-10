import psycopg
import pytest

import benchmark_data


@pytest.mark.parametrize("scenario", ["matching", "empty", "changed", "unavailable"])
def test_database_is_only_used_when_complete_and_equal_to_the_release(monkeypatch, scenario):
    packaged = benchmark_data.packaged_benchmark(benchmark_data.release_manifest())

    def query(dsn, manifest):
        assert dsn == "example-dsn"
        assert manifest["version"] == "0.2.0"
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
