
from pathlib import Path
from importlib import import_module
from importlib.metadata import version
import json
import sys
import joblib

# =====================================================
# NUTRICARE AI
# STEP 12.1 - EXPLAINABLE AI ENVIRONMENT SETUP
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models" / "optimized"
SPLIT_DIR = BASE_DIR / "data" / "splits"
REPORT_DIR = BASE_DIR / "reports" / "xai"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

errors = []
library_results = []
model_results = []

print("=" * 65)
print("NUTRICARE AI - EXPLAINABLE AI SETUP")
print("=" * 65)

# =====================================================
# 1. LIBRARY VERIFICATION
# =====================================================

libraries = {
    "shap": "shap",
    "numpy": "numpy",
    "pandas": "pandas",
    "sklearn": "scikit-learn",
    "joblib": "joblib",
    "matplotlib": "matplotlib",
    "seaborn": "seaborn",
    "lightgbm": "lightgbm",
    "xgboost": "xgboost"
}

print("\nLIBRARY VERIFICATION")

for module_name, package_name in libraries.items():

    try:

        import_module(module_name)

        installed_version = version(package_name)

        library_results.append({
            "library": package_name,
            "version": installed_version,
            "status": "SUCCESS"
        })

        print(
            f"{package_name}: "
            f"{installed_version} - SUCCESS"
        )

    except Exception as error:

        errors.append(
            f"{package_name}: {error}"
        )

        library_results.append({
            "library": package_name,
            "status": "FAILED",
            "error": str(error)
        })

        print(f"{package_name}: FAILED")

# =====================================================
# 2. MODEL CONFIGURATION
# =====================================================

configs = [
    {
        "id": "model1_food",
        "file": "food_recommendation_model.joblib"
    },
    {
        "id": "model2_compliance",
        "file": "dietary_compliance_model.joblib"
    },
    {
        "id": "model3_health",
        "file": "health_trend_model.joblib"
    }
]

# =====================================================
# 3. MODEL AND METADATA VERIFICATION
# =====================================================

print("\nMODEL VERIFICATION")

for config in configs:

    model_id = config["id"]

    folder = MODEL_DIR / model_id

    model_path = folder / config["file"]

    metadata_path = folder / "model_metadata.json"

    try:

        if not model_path.is_file():
            raise FileNotFoundError(model_path)

        if not metadata_path.is_file():
            raise FileNotFoundError(metadata_path)

        # Load trusted local model files only.

        model = joblib.load(model_path)

        with open(
            metadata_path,
            encoding="utf-8"
        ) as file:

            metadata = json.load(file)

        features = metadata.get("feature_columns")

        if not isinstance(features, list) or not features:

            raise ValueError(
                "Missing feature_columns metadata"
            )

        if len(features) != len(set(features)):

            raise ValueError(
                "Duplicate feature names"
            )

        if not callable(getattr(model, "predict", None)):

            raise ValueError(
                "Model does not support prediction"
            )

        if hasattr(model, "feature_names_in_"):

            if list(model.feature_names_in_) != features:

                raise ValueError(
                    "Model feature order mismatch"
                )

        # Identify fitted pipeline structure.

        pipeline_steps = []

        if hasattr(model, "named_steps"):

            pipeline_steps = [
                {
                    "step": name,
                    "type": type(step).__name__
                }
                for name, step
                in model.named_steps.items()
            ]

        model_results.append({
            "model_id": model_id,
            "model_path": str(model_path),
            "model_type": type(model).__name__,
            "feature_count": len(features),
            "feature_columns": features,
            "pipeline_steps": pipeline_steps,
            "status": "SUCCESS"
        })

        print("\nModel:", model_id)
        print("Model type:", type(model).__name__)
        print("Input features:", len(features))
        print("Pipeline steps:", pipeline_steps)
        print("Model loading: SUCCESS")

    except Exception as error:

        errors.append(
            f"{model_id}: {error}"
        )

        print(model_id, ": FAILED")
        print("Error:", error)

# =====================================================
# 4. DATASET VERIFICATION
# =====================================================

print("\nDATASET VERIFICATION")

dataset_count = 0

for config in configs:

    model_id = config["id"]

    # Use training and validation data for XAI
    # development. Do not reuse test data for tuning.

    for split in ["train", "validation"]:

        path = (
            SPLIT_DIR
            / model_id
            / f"{split}.csv"
        )

        try:

            import pandas as pd

            if not path.is_file():

                raise FileNotFoundError(path)

            sample = pd.read_csv(
                path,
                nrows=5
            )

            if sample.empty:

                raise ValueError("Empty dataset")

            result = next(
                (
                    item for item in model_results
                    if item["model_id"] == model_id
                ),
                None
            )

            if result is None:

                raise ValueError(
                    "Model verification incomplete"
                )

            missing = [
                col
                for col in result["feature_columns"]
                if col not in sample.columns
            ]

            if missing:

                raise ValueError(
                    f"Missing features: {missing}"
                )

            dataset_count += 1

            print(
                f"{model_id}/{split}.csv: SUCCESS"
            )

        except Exception as error:

            errors.append(
                f"{model_id}/{split}: {error}"
            )

            print(
                f"{model_id}/{split}.csv: FAILED"
            )

# =====================================================
# 5. CREATE XAI REPORT DIRECTORIES
# =====================================================

for folder_name in [
    "model1_food",
    "model2_compliance",
    "model3_health",
    "patient_explanations",
    "summary"
]:

    (REPORT_DIR / folder_name).mkdir(
        parents=True,
        exist_ok=True
    )

# =====================================================
# 6. SAVE SETUP REPORT
# =====================================================

summary = {
    "project": "NutriCare AI",
    "stage": "Explainable AI Setup",
    "python_version": sys.version,
    "libraries": library_results,
    "models": model_results,
    "datasets_verified": dataset_count,
    "errors": errors,
    "setup_success": len(errors) == 0,
    "shap_explanations_generated": False,
    "model_retraining": False,
    "test_data_used": False,
    "clinical_validation": False,
    "clinical_deployment_approved": False
}

report_path = REPORT_DIR / "xai_setup_report.json"

with open(
    report_path,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        summary,
        file,
        indent=4
    )

# =====================================================
# 7. FINAL SUMMARY
# =====================================================

print("\n" + "=" * 65)
print("FINAL XAI SETUP SUMMARY")
print("=" * 65)

print("Required libraries:", len(libraries))

print(
    "Libraries verified:",
    sum(
        item["status"] == "SUCCESS"
        for item in library_results
    )
)

print("Total models:", len(configs))
print("Models successfully loaded:", len(model_results))
print("Datasets verified:", dataset_count)
print("Setup errors:", len(errors))

print("Model retraining: NO")
print("Test data used: NO")
print("SHAP explanations generated: NO")
print("Clinical validation: PENDING")
print("Clinical deployment: NOT APPROVED")

print("Reports saved:", REPORT_DIR)

if errors:

    print("\nERROR DETAILS")

    for error in errors:
        print("-", error)

    raise SystemExit(
        "XAI SETUP FAILED"
    )

print("\n" + "=" * 65)
print("EXPLAINABLE AI SETUP COMPLETED")
print("=" * 65)
