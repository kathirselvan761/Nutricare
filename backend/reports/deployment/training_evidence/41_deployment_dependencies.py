# =====================================================
# NUTRICARE AI - DEPLOYMENT STEP 4
# PYTHON DEPENDENCIES CONFIGURATION
# =====================================================

from pathlib import Path
from importlib.metadata import version
from datetime import datetime, timezone

import sys
import json
import subprocess

# Project paths

ROOT = Path(__file__).resolve().parents[1]

DEPLOYMENT = ROOT / "deployment"
REPORTS = ROOT / "reports" / "deployment"

REPORTS.mkdir(parents=True, exist_ok=True)

print("=" * 60)
print("NUTRICARE AI - DEPLOYMENT STEP 4")
print("=" * 60)

# Verify STEP 3

verification_file = REPORTS / "model_verification.json"

if not verification_file.exists():
    raise FileNotFoundError("STEP 3 report not found")

verification = json.loads(
    verification_file.read_text(encoding="utf-8")
)

if verification.get("verification_status") != "SUCCESS":
    raise RuntimeError("STEP 3 verification failed")

if verification.get("models_passed") != 3:
    raise RuntimeError("All three models must pass")

print("STEP 3 verification: PASS")

# Detect Python version

python_version = sys.version.split()[0]

print("\nPython version:", python_version)

# Verify backend imports

import fastapi
import uvicorn
import pydantic

print("Backend imports: PASS")

# Required dependencies

packages = [
    "scikit-learn",
    "numpy",
    "pandas",
    "scipy",
    "lightgbm",
    "xgboost",
    "joblib",
    "threadpoolctl",
    "fastapi",
    "uvicorn",
    "pydantic"
]

dependencies = {}

print("\nREQUIRED DEPENDENCIES")
print("-" * 60)

for package in packages:

    installed_version = version(package)

    dependencies[package] = installed_version

    print(f"{package}=={installed_version}")

# Verify previous environment

previous_environment = verification["environment"]

if previous_environment["python_version"] != python_version:
    raise RuntimeError("Python version mismatch")

for package, old_version in previous_environment["packages"].items():

    if dependencies.get(package) != old_version:
        raise RuntimeError(
            f"Dependency version mismatch: {package}"
        )

print("\nModel dependency versions: PASS")

# Check dependency conflicts

subprocess.run(
    [sys.executable, "-m", "pip", "check"],
    check=True
)

# Generate requirements.txt

requirements = "\n".join(
    f"{package}=={installed_version}"
    for package, installed_version in dependencies.items()
)

requirements_file = DEPLOYMENT / "requirements.txt"

requirements_file.write_text(
    requirements + "\n",
    encoding="utf-8"
)

print("requirements.txt: CREATED")

# Generate .python-version

python_version_file = DEPLOYMENT / ".python-version"

python_version_file.write_text(
    python_version + "\n",
    encoding="utf-8"
)

print(".python-version: CREATED")

# Save configuration report

summary = {
    "project": "NutriCare AI",
    "deployment_step": 4,
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "python_version": python_version,
    "total_dependencies": len(dependencies),
    "dependencies": dependencies,
    "backend_imports": "PASS",
    "model_dependency_versions": "PASS",
    "local_dependency_conflicts": 0,
    "requirements_file_created": True,
    "python_version_file_created": True,
    "model_retraining": False,
    "cloud_compatibility_verified": False,
    "cloud_deployed": False,
    "clinical_deployment": "NOT APPROVED",
    "configuration_status": "SUCCESS"
}

report_file = REPORTS / "dependency_configuration.json"

report_file.write_text(
    json.dumps(summary, indent=4),
    encoding="utf-8"
)

# Final summary

print("\n" + "=" * 60)
print("FINAL DEPENDENCY CONFIGURATION SUMMARY")
print("=" * 60)

print("Python version:", python_version)
print("Total dependencies:", len(dependencies))
print("Backend imports: PASS")
print("Model dependency versions: PASS")
print("Local dependency conflicts: 0")
print("requirements.txt: CREATED")
print(".python-version: CREATED")
print("Model retraining: False")
print("Cloud compatibility verified: False")
print("Cloud deployed: False")
print("Clinical deployment: NOT APPROVED")
print("Configuration status: SUCCESS")

print("\nReport saved:", report_file)

print("\nDEPLOYMENT STEP 4 COMPLETED SUCCESSFULLY")