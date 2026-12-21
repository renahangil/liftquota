"""Capture and reconcile the runtime used for offline policy artifacts."""

import platform
from importlib.metadata import PackageNotFoundError, version


PACKAGES = (
    "metalearners", "polars", "numpy", "scipy", "scikit-learn", "pyarrow", "psutil",
    "joblib", "threadpoolctl",
)


def capture_environment():
    try:
        packages = {name: version(name) for name in PACKAGES}
    except PackageNotFoundError as exc:
        raise ValueError(f"Missing model environment package: {exc.name}") from exc
    return {"python": platform.python_version(), "packages": packages}


def reconcile_environment(expected, actual, reference):
    recorded_packages = expected.get("packages")
    if not isinstance(recorded_packages, dict):
        raise ValueError(f"Missing package versions in the {reference}")
    differences = []
    if expected.get("python") != actual["python"]:
        differences.append(f"python ({expected.get('python')!r} -> {actual['python']!r})")
    for name in sorted(recorded_packages.keys() | actual["packages"].keys()):
        recorded = recorded_packages.get(name)
        installed = actual["packages"].get(name)
        if recorded != installed:
            differences.append(f"{name} ({recorded!r} -> {installed!r})")
    if differences:
        raise ValueError(f"Runtime differs from the {reference}: {', '.join(differences)}")
