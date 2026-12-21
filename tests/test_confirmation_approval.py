"""Synthetic acceptance tests for the reserved evaluation gate."""

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from scripts import confirm_policies as confirmation, develop_policies as development
from scripts.freeze_policy_candidates import freeze_candidates
from scripts.model_environment import capture_environment
from scripts.validate_criteo import FEATURES, FINAL_TEST, freeze, sha256


def write_json(path, content):
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def frozen_run(tmp_path_factory):
    root = tmp_path_factory.mktemp("frozen-run")
    values = np.tile(np.arange(250, dtype=float), 2)
    treatment = np.repeat([0, 1], 250).astype(np.uint8)
    visit = ((values + treatment) % 3 == 0).astype(np.uint8)
    source = root / "criteo.parquet"
    pq.write_table(pa.table({
        **{name: values for name in FEATURES}, "treatment": treatment,
        "visit": visit, "conversion": np.zeros_like(visit),
    }), source, row_group_size=17)
    ingestion = write_json(root / "manifest.json", {
        "parquet_sha256": sha256(source),
        "counts": {"parquet": len(values), "by_arm": [
            {"rows": int((treatment == a).sum()), "visits": int(visit[treatment == a].sum())}
            for a in (0, 1)
        ]},
    })
    split_dir = root / "split"
    freeze(ingestion, split_dir)
    split = split_dir / "manifest.json"
    sample = development.load_development(source, split, 1)
    experiment = write_json(root / "experiment.json", {
        "methodology": "ML-E2E-001-V1.5", "split_manifest_sha256": sha256(split),
        "code_sha256": sha256(Path(development.__file__)), "sample_divisor": 1,
        "development_rows": len(sample[0]), **capture_environment(),
    })
    candidate_dir = root / "candidates"
    freeze_candidates(source, split, experiment, candidate_dir)
    return source, split, candidate_dir / "manifest.json", experiment


def approval_record(tmp_path, frozen_run, changes=None):
    _, _, candidate, experiment = frozen_run
    record = {
        "schema_version": "1.0", "experiment_id": f"sha256:{sha256(experiment)}",
        "candidate_manifest_sha256": sha256(candidate), "decision": "approved",
        "reviewer": "test-reviewer", "approved_at": "2025-01-01T12:00:00Z",
        "decision_reference": "test decision T01",
    }
    record.update(changes or {})
    approval = write_json(tmp_path / "approval.json", record)
    registry = write_json(tmp_path / "registry.json", {
        "schema_version": "1.0", "approvals": {sha256(approval): "test-reviewer"},
    })
    return approval, registry


def test_t01_valid_approval_and_t10_run_provenance(tmp_path, frozen_run):
    approval, registry = approval_record(tmp_path, frozen_run)
    output = tmp_path / "result"
    confirmation.confirm(*frozen_run, approval, registry, output)
    opened = json.loads((output / "fold-opening.json").read_bytes())
    results = json.loads((output / "confirmation.json").read_bytes())
    assert opened == results["run"]
    assert opened["fold"] == FINAL_TEST
    assert opened["experiment_sha256"] == sha256(frozen_run[3])
    assert opened["candidate_manifest_sha256"] == sha256(frozen_run[2])
    assert opened["approval"] == {
        **json.loads(approval.read_bytes()), "record_sha256": sha256(approval),
        "registry_sha256": sha256(registry),
    }
    assert results["eligible_rows"] == json.loads(frozen_run[1].read_bytes())["final_test_rows"]


@pytest.mark.parametrize(("changes", "error"), [
    pytest.param(None, "requires a human approval", id="T02-missing-approval"),
    pytest.param({"candidate_manifest_sha256": "0" * 64}, "frozen candidate manifest", id="T03-wrong-hash"),
    pytest.param({"decision_reference": ""}, "Incomplete", id="T04-incomplete-record"),
    pytest.param({"reviewer": "untrusted"}, "not authorized", id="T05-unauthorized-reviewer"),
    pytest.param({"decision": "rejected"}, "does not approve", id="T06-rejected"),
    pytest.param({"approved_at": "2025-02-30T12:00:00Z"}, "Invalid UTC", id="T07-invalid-date"),
    pytest.param({"approved_at": "9999-01-01T12:00:00Z"}, "Invalid UTC", id="T07-future-date"),
    pytest.param({"experiment_id": "sha256:" + "0" * 64}, "different experiment", id="T08-wrong-experiment"),
])
def test_t12_unauthorized_runs_never_open_parquet_or_load_models(tmp_path, frozen_run, monkeypatch, changes, error):
    approval, registry = approval_record(tmp_path, frozen_run, changes)
    if changes is None:
        approval.unlink()

    def forbidden(*args, **kwargs):
        pytest.fail("Unauthorized run accessed evaluation inputs")

    monkeypatch.setattr(confirmation.pq, "ParquetFile", forbidden)
    monkeypatch.setattr(confirmation.joblib, "load", forbidden)
    source, split, candidate, experiment = frozen_run
    output = tmp_path / "result"
    with pytest.raises(ValueError, match=error):
        confirmation.confirm(source, split, candidate, experiment, approval, registry, output)
    assert not output.exists()


def test_t09_rejects_changed_manifest_and_experiment(tmp_path, frozen_run):
    source, split, candidate, experiment = frozen_run
    approval, registry = approval_record(tmp_path, frozen_run)
    changed = tmp_path / "changed.json"
    changed.write_bytes(candidate.read_bytes() + b"\n")
    output = tmp_path / "result"
    with pytest.raises(ValueError, match="frozen candidate manifest"):
        confirmation.confirm(source, split, changed, experiment, approval, registry, output)
    changed.write_bytes(experiment.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Unexpected SHA-256"):
        confirmation.confirm(source, split, candidate, changed, approval, registry, output)
    assert not output.exists()


def test_t09_rejects_changed_model_before_deserialization(tmp_path, frozen_run, monkeypatch):
    source, split, candidate, experiment = frozen_run
    approval, registry = approval_record(tmp_path, frozen_run)
    copy = tmp_path / "manifest.json"
    copy.write_bytes(candidate.read_bytes())
    (tmp_path / "propensity.joblib").write_bytes(b"changed")

    def forbidden(*args, **kwargs):
        pytest.fail("Changed model was deserialized")

    monkeypatch.setattr(confirmation.joblib, "load", forbidden)
    with pytest.raises(ValueError, match="Unexpected SHA-256 for propensity.joblib"):
        confirmation.confirm(source, split, copy, experiment, approval, registry, tmp_path / "result")


def test_t11_preserves_existing_result_directory(tmp_path, frozen_run):
    approval, registry = approval_record(tmp_path, frozen_run)
    output = tmp_path / "result"
    output.mkdir()
    result = write_json(output / "confirmation.json", {"run": {"approval": "historical record"}})
    original = result.read_bytes()
    with pytest.raises(FileExistsError):
        confirmation.confirm(*frozen_run, approval, registry, output)
    assert result.read_bytes() == original


@pytest.mark.parametrize(("field", "package"), [
    ("python", None), ("packages", "scikit-learn"), ("packages", "joblib"),
    ("packages", "threadpoolctl"),
])
def test_freezing_rejects_environment_drift_before_loading_data(tmp_path, frozen_run, monkeypatch, field, package):
    source, split, _, experiment = frozen_run
    report = json.loads(experiment.read_bytes())
    if package is None:
        report[field] = "0.0.0"
    else:
        report[field][package] = "0.0.0"
    altered = write_json(tmp_path / "development.json", report)
    output = tmp_path / "candidates"

    def forbidden(*args, **kwargs):
        pytest.fail("Environment drift reached data loading or refitting")

    monkeypatch.setattr(development, "load_development", forbidden)
    with pytest.raises(ValueError, match=package or field):
        freeze_candidates(source, split, altered, output)
    assert not output.exists()


def test_frozen_environment_matches_the_runtime(tmp_path, frozen_run):
    _, _, candidate, _ = frozen_run
    manifest = json.loads(candidate.read_bytes())
    runtime = capture_environment()
    assert {name: manifest[name] for name in runtime} == runtime
    assert {"joblib", "threadpoolctl"} <= manifest["packages"].keys()

    approval, registry = approval_record(tmp_path, frozen_run)
    output = tmp_path / "result"
    confirmation.confirm(*frozen_run, approval, registry, output)
    run = json.loads((output / "fold-opening.json").read_bytes())
    assert {name: run[name] for name in runtime} == runtime


def test_confirmation_rejects_candidates_without_serialization_versions(tmp_path, frozen_run, monkeypatch):
    source, split, candidate, experiment = frozen_run
    manifest = json.loads(candidate.read_bytes())
    del manifest["packages"]["joblib"]
    incomplete = write_json(tmp_path / "incomplete.json", manifest)
    altered_run = source, split, incomplete, experiment
    approval, registry = approval_record(tmp_path, altered_run)

    def forbidden(*args, **kwargs):
        pytest.fail("Incomplete runtime metadata reached Parquet or model loading")

    monkeypatch.setattr(confirmation.pq, "ParquetFile", forbidden)
    monkeypatch.setattr(confirmation.joblib, "load", forbidden)
    output = tmp_path / "result"
    with pytest.raises(ValueError, match="frozen candidate manifest: joblib"):
        confirmation.confirm(*altered_run, approval, registry, output)
    assert not output.exists()
