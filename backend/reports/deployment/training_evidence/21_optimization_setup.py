
from pathlib import Path
import importlib
import sys
import json
import hashlib
import platform
import shutil
import pandas as pd

# =====================================================
# NUTRICARE AI
# STEP 11.1 - MODEL OPTIMIZATION SETUP
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models"
SPLIT_DIR = BASE_DIR / "data" / "splits"

REPORT_DIR = (
    BASE_DIR / "reports" / "optimization"
)

OPTIMIZED_DIR = MODEL_DIR / "optimized"

BACKUP_DIR = (
    BASE_DIR / "backups" / "initial_models"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)
OPTIMIZED_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

errors = []
library_records = []
file_records = []

print("=" * 65)
print("NUTRICARE AI - MODEL OPTIMIZATION SETUP")
print("=" * 65)

# =====================================================
# 1. SYSTEM INFORMATION
# =====================================================

print("\nSYSTEM INFORMATION")

print("Python:", sys.version.split()[0])
print("Operating system:", platform.system())
print("Project folder:", BASE_DIR)

# =====================================================
# 2. VERIFY REQUIRED LIBRARIES
# =====================================================

libraries = [
    "numpy",
    "pandas",
    "sklearn",
    "joblib",
    "xgboost",
    "lightgbm",
    "optuna",
    "matplotlib",
    "seaborn"
]

print("\nLIBRARY VERIFICATION")

for library in libraries:

    try:

        module = importlib.import_module(
            library
        )

        version = getattr(
            module,
            "__version__",
            "Available"
        )

        print(
            f"{library:15} {version} SUCCESS"
        )

        library_records.append({
            "library": library,
            "version": str(version),
            "status": "SUCCESS"
        })

    except Exception as error:

        print(
            f"{library:15} FAILED"
        )

        errors.append(
            f"{library}: {error}"
        )

        library_records.append({
            "library": library,
            "version": None,
            "status": "FAILED"
        })

pd.DataFrame(
    library_records
).to_csv(
    REPORT_DIR / "library_verification.csv",
    index=False
)

# =====================================================
# 3. MODEL CONFIGURATION
# =====================================================

models = {
    "model1_food":
        "food_recommendation_model.joblib",

    "model2_compliance":
        "dietary_compliance_model.joblib",

    "model3_health":
        "health_trend_model.joblib"
}

# =====================================================
# 4. FILE VERIFICATION FUNCTION
# =====================================================

def verify_file(path):

    exists = (
        path.is_file()
        and path.stat().st_size > 0
    )

    size_mb = (
        path.stat().st_size / 1_000_000
        if exists else 0
    )

    status = (
        "SUCCESS" if exists else "FAILED"
    )

    print(
        f"{path.name}: {status}"
    )

    file_records.append({
        "path": str(path),
        "size_mb": round(size_mb, 4),
        "status": status
    })

    if not exists:

        errors.append(
            f"Missing or empty file: {path}"
        )

    return exists

# =====================================================
# 5. VERIFY EXISTING MODELS
# =====================================================

print("\nEXISTING MODEL VERIFICATION")

for folder, filename in models.items():

    print("\nMODEL:", folder)

    model_path = (
        MODEL_DIR / folder / filename
    )

    metadata_path = (
        MODEL_DIR / folder /
        "model_metadata.json"
    )

    verify_file(model_path)

    if verify_file(metadata_path):

        try:

            with open(
                metadata_path,
                encoding="utf-8"
            ) as file:

                metadata = json.load(file)

            print(
                "Algorithm:",
                metadata.get("model_name")
            )

            features = metadata.get(
                "feature_columns"
            )

            if not isinstance(
                features, list
            ) or not features:

                errors.append(
                    f"{folder}: Missing feature list"
                )

            else:

                print(
                    "Input features:",
                    len(features)
                )

        except Exception as error:

            errors.append(
                f"{folder}: {error}"
            )

# =====================================================
# 6. VERIFY OPTIMIZATION DATASETS
# =====================================================

print("\nDATASET VERIFICATION")

for folder in models:

    print("\nDATASET:", folder)

    for split in [
        "train",
        "validation"
    ]:

        path = (
            SPLIT_DIR / folder /
            f"{split}.csv"
        )

        verify_file(path)

print(
    "\nPreviously evaluated test datasets "
    "will not be used for optimization."
)

# =====================================================
# 7. VERIFY USER SPLIT
# =====================================================

allocation_path = (
    SPLIT_DIR / "master_user_split.csv"
)

if verify_file(allocation_path):

    allocation = pd.read_csv(
        allocation_path,
        dtype={"user_id": "string"}
    )

    if not {
        "user_id", "split"
    }.issubset(allocation.columns):

        errors.append(
            "Invalid master user split columns"
        )

    else:

        print("\nMASTER USER SPLIT")

        print(
            allocation["split"]
            .value_counts()
            .to_string()
        )

        if allocation["user_id"].isna().any():

            errors.append(
                "Missing master user IDs"
            )

        if allocation["user_id"].duplicated().any():

            errors.append(
                "Duplicate master user IDs"
            )

# =====================================================
# 8. VERIFY EVALUATION REPORT
# =====================================================

evaluation_path = (
    BASE_DIR / "reports" /
    "evaluation" /
    "final_model_evaluation.csv"
)

print("\nPREVIOUS EVALUATION REPORT")

if verify_file(evaluation_path):

    evaluation = pd.read_csv(
        evaluation_path
    )

    print(
        evaluation.to_string(index=False)
    )

# =====================================================
# 9. SAVE VERIFICATION REPORT
# =====================================================

pd.DataFrame(
    file_records
).to_csv(
    REPORT_DIR / "file_verification.csv",
    index=False
)

if errors:

    print("\nSETUP ERRORS")

    for error in errors:

        print("-", error)

    raise SystemExit(
        "\nSETUP FAILED. Fix errors before continuing."
    )

# =====================================================
# 10. BACKUP ORIGINAL MODELS
# =====================================================

def file_hash(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            digest.update(block)

    return digest.hexdigest()


print("\nORIGINAL MODEL BACKUP")

backup_records = []

for folder, filename in models.items():

    destination = BACKUP_DIR / folder

    destination.mkdir(
        parents=True,
        exist_ok=True
    )

    for name in [
        filename,
        "model_metadata.json"
    ]:

        source = MODEL_DIR / folder / name
        backup = destination / name

        if not backup.exists():

            shutil.copy2(
                source,
                backup
            )

        source_hash = file_hash(source)
        backup_hash = file_hash(backup)

        if source_hash != backup_hash:

            raise ValueError(
                f"Backup mismatch: {backup}"
            )

        backup_records.append({
            "model": folder,
            "file": name,
            "sha256": source_hash,
            "status": "VERIFIED"
        })

        print(
            f"{folder}/{name}: VERIFIED"
        )

pd.DataFrame(
    backup_records
).to_csv(
    REPORT_DIR / "backup_verification.csv",
    index=False
)

# =====================================================
# 11. CREATE OPTIMIZED MODEL DIRECTORIES
# =====================================================

for folder in models:

    (
        OPTIMIZED_DIR / folder
    ).mkdir(
        parents=True,
        exist_ok=True
    )

# =====================================================
# 12. SAVE OPTIMIZATION CONFIGURATION
# =====================================================

configuration = {

    "project": "NutriCare AI",

    "stage": "Model optimization",

    "random_state": 42,

    "parallel_workers": 2,

    "cross_validation_folds": 3,

    "optimization_trials": 20,

    "group_column": "user_id",

  "candidate_algorithms": [
    "random_forest",
    "xgboost",
    "lightgbm"
],

    "selection_metrics": {

        "model1_food":
            "average_precision",

        "model2_compliance":
            "mean_absolute_error",

        "model3_health":
            "macro_f1"
    },

    "use_test_for_optimization": False,

    "fresh_holdout_required": True,

    "preserve_original_models": True,

    "is_synthetic": True,

    "clinical_validation": False,

    "deployment_ready": False
}

with open(
    REPORT_DIR / "optimization_config.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        configuration,
        file,
        indent=4
    )

# =====================================================
# 13. FINAL SETUP SUMMARY
# =====================================================

print("\n" + "=" * 65)
print("FINAL OPTIMIZATION SETUP SUMMARY")
print("=" * 65)

print("Required libraries:", len(libraries))
print("Library verification: SUCCESS")

print("Existing models:", len(models))
print("Model verification: SUCCESS")

print("Dataset verification: SUCCESS")
print("Original model backup: SUCCESS")

print("Candidate algorithms: 3")

print("Test data used for tuning: NO")

print("Fresh holdout required: YES")

print("Optimized model folder:", OPTIMIZED_DIR)
print("Backup folder:", BACKUP_DIR)
print("Reports folder:", REPORT_DIR)

print("\n" + "=" * 65)
print("MODEL OPTIMIZATION SETUP COMPLETED")
print("=" * 65)
