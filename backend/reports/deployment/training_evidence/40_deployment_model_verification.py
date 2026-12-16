# =====================================================
# NUTRICARE AI - DEPLOYMENT STEP 3
# MODEL LOADING AND METADATA VERIFICATION
# =====================================================

from pathlib import Path
from importlib.metadata import version
import json
import joblib
import hashlib
import sys
import warnings

from sklearn.exceptions import InconsistentVersionWarning

warnings.filterwarnings(
    "error",
    category=InconsistentVersionWarning
)

ROOT = Path(__file__).resolve().parents[1]

MODEL_DIR = ROOT / "deployment" / "models"
ORIGINAL_DIR = ROOT / "models" / "optimized"

REPORT_DIR = ROOT / "reports" / "deployment"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

REPORT_FILE = REPORT_DIR / "model_verification.json"

MODELS = {
    "model1_food": {
        "file": "food_recommendation_model.joblib",
        "features": 28,
        "task": "classification"
    },
    "model2_compliance": {
        "file": "dietary_compliance_model.joblib",
        "features": 8,
        "task": "regression"
    },
    "model3_health": {
        "file": "health_trend_model.joblib",
        "features": 14,
        "task": "classification"
    }
}


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


print("=" * 60)
print("NUTRICARE AI - DEPLOYMENT STEP 3")
print("=" * 60)

# Check environment

packages = [
    "scikit-learn",
    "numpy",
    "pandas",
    "scipy",
    "lightgbm",
    "xgboost",
    "joblib"
]

environment = {
    "python_version": sys.version.split()[0],
    "packages": {}
}

print("\nPYTHON ENVIRONMENT")
print("Python:", environment["python_version"])

for package in packages:
    installed_version = version(package)
    environment["packages"][package] = installed_version
    print(f"{package}: {installed_version}")


# Verify models

results = {}
passed = 0
failed = 0
total_features = 0

for name, config in MODELS.items():

    print("\n" + "=" * 60)
    print("VERIFYING:", name.upper())
    print("=" * 60)

    try:

        model_path = MODEL_DIR / name / config["file"]
        metadata_path = MODEL_DIR / name / "model_metadata.json"

        # Check required files

        for path in [model_path, metadata_path]:

            if not path.is_file():
                raise FileNotFoundError(path)

            if path.stat().st_size == 0:
                raise ValueError(f"Empty file: {path}")

            original = ORIGINAL_DIR / name / path.name

            if file_hash(path) != file_hash(original):
                raise ValueError(f"Hash mismatch: {path}")

        print("File integrity: PASS")

        # Load metadata

        with metadata_path.open(
            "r",
            encoding="utf-8-sig"
        ) as file:

            metadata = json.load(file)

        if not isinstance(metadata, dict) or not metadata:
            raise ValueError("Invalid metadata")

        print("Metadata loading: SUCCESS")
        print("Metadata keys:", list(metadata.keys()))

        # Load trusted trained model

        model = joblib.load(model_path)

        print("Model loading: SUCCESS")
        print("Model type:", type(model).__name__)

        # Check prediction method

        if not callable(getattr(model, "predict", None)):
            raise ValueError("predict() unavailable")

        # Extract input features

        feature_names = getattr(
            model,
            "feature_names_in_",
            None
        )

        if feature_names is None and hasattr(model, "steps"):

            feature_names = getattr(
                model.steps[0][1],
                "feature_names_in_",
                None
            )

        if feature_names is None:
            raise ValueError("Input feature names unavailable")

        features = [str(x) for x in feature_names]

        feature_count = len(features)

        if feature_count != config["features"]:
            raise ValueError(
                f"Expected {config['features']} features, "
                f"found {feature_count}"
            )

        if len(set(features)) != feature_count:
            raise ValueError("Duplicate input features")

        declared_count = getattr(
            model,
            "n_features_in_",
            feature_count
        )

        if int(declared_count) != feature_count:
            raise ValueError("Model feature count mismatch")

        print("Expected features:", config["features"])
        print("Actual features:", feature_count)
        print("Feature verification: PASS")

        print("\nINPUT FEATURES:")

        for index, feature in enumerate(features, 1):
            print(f"{index}. {feature}")

        # Classification verification

        classes = []

        if config["task"] == "classification":

            if not callable(
                getattr(model, "predict_proba", None)
            ):
                raise ValueError("predict_proba unavailable")

            classes = getattr(model, "classes_", None)

            if classes is None or len(classes) < 2:
                raise ValueError("Invalid classifier classes")

            classes = classes.tolist()

            print("Classes:", classes)

        # Pipeline details

        pipeline_steps = []

        if hasattr(model, "steps"):

            print("\nPIPELINE STEPS:")

            for step_name, step in model.steps:

                step_type = type(step).__name__

                print(f"{step_name}: {step_type}")

                pipeline_steps.append({
                    "name": step_name,
                    "type": step_type
                })

        results[name] = {
            "status": "PASS",
            "model_file": config["file"],
            "model_type": type(model).__name__,
            "task": config["task"],
            "feature_count": feature_count,
            "input_features": features,
            "classes": classes,
            "pipeline_steps": pipeline_steps,
            "metadata_keys": list(metadata.keys()),
            "file_integrity": "PASS",
            "clinical_use_allowed": False
        }

        passed += 1
        total_features += feature_count

        print("\nMODEL VERIFICATION: PASS")

    except Exception as error:

        failed += 1

        results[name] = {
            "status": "FAIL",
            "error": str(error)
        }

        print("\nMODEL VERIFICATION: FAIL")
        print("Error:", error)


# Final report

summary = {
    "project": "NutriCare AI",
    "deployment_step": 3,
    "environment": environment,
    "total_models": len(MODELS),
    "models_passed": passed,
    "models_failed": failed,
    "total_input_features": total_features,
    "model_results": results,
    "model_retraining": False,
    "patient_data_used": False,
    "prediction_test_performed": False,
    "clinical_deployment": "NOT APPROVED",
    "verification_status": (
        "SUCCESS" if failed == 0 else "FAILED"
    )
}

with REPORT_FILE.open("w", encoding="utf-8") as file:

    json.dump(summary, file, indent=4, allow_nan=False)


print("\n" + "=" * 60)
print("FINAL VERIFICATION SUMMARY")
print("=" * 60)

print("Total models:", len(MODELS))
print("Models passed:", passed)
print("Models failed:", failed)
print("Total input features:", total_features)
print("Model retraining: False")
print("Prediction test performed: False")
print("Patient data used: False")
print("Clinical deployment: NOT APPROVED")
print("Report saved:", REPORT_FILE)

if failed == 0:
    print("\nDEPLOYMENT STEP 3 COMPLETED SUCCESSFULLY")
else:
    print("\nDEPLOYMENT STEP 3 FAILED")
    sys.exit(1)