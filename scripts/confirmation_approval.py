"""Validate a recorded human decision against an owner-managed registry."""

import json
import re
from datetime import UTC, datetime
from hashlib import sha256


def file_digest(content):
    return sha256(content).hexdigest()


def validate_approval(approval_path, registry_path, candidate_sha256, experiment_id):
    if not approval_path.is_file():
        raise ValueError("Confirmation requires a human approval record")
    raw = approval_path.read_bytes()
    approval = json.loads(raw)
    if (not isinstance(approval, dict) or approval.get("schema_version") != "1.0"
            or any(not isinstance(approval.get(field), str) or not approval[field].strip()
                   for field in ("experiment_id", "candidate_manifest_sha256", "decision",
                                 "reviewer", "approved_at", "decision_reference"))):
        raise ValueError("Incomplete or unsupported human approval record")
    if approval["decision"] != "approved":
        raise ValueError("Human decision does not approve confirmation")
    if approval["experiment_id"] != experiment_id:
        raise ValueError("Human approval refers to a different experiment")
    if approval["candidate_manifest_sha256"] != candidate_sha256:
        raise ValueError("Human approval does not match the frozen candidate manifest")
    try:
        stamp = approval["approved_at"]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", stamp):
            raise ValueError
        approved_at = datetime.fromisoformat(stamp)
        if approved_at > datetime.now(UTC):
            raise ValueError
    except ValueError as exc:
        raise ValueError("Invalid UTC human approval timestamp") from exc

    registry_raw = registry_path.read_bytes()
    registry = json.loads(registry_raw)
    if (not isinstance(registry, dict) or registry.get("schema_version") != "1.0"
            or not isinstance(registry.get("approvals"), dict)):
        raise ValueError("Invalid trusted approval registry")
    approval_digest = file_digest(raw)
    if registry["approvals"].get(approval_digest) != approval["reviewer"]:
        raise ValueError("Approval record and reviewer are not authorized by the trusted registry")
    return {
        **{field: approval[field] for field in ("schema_version", "experiment_id", "candidate_manifest_sha256",
                                               "decision", "reviewer", "approved_at", "decision_reference")},
        "record_sha256": approval_digest,
        "registry_sha256": file_digest(registry_raw),
    }
