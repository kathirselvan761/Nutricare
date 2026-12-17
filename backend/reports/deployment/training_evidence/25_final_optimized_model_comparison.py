
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# =====================================================
# NUTRICARE AI
# STEP 11.8 - FINAL OPTIMIZED MODEL COMPARISON
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models" / "optimized"

REPORT_DIR = (
    BASE_DIR / "reports" / "final_optimization"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 70)
print("NUTRICARE AI - FINAL OPTIMIZED MODEL COMPARISON")
print("=" * 70)

# =====================================================
# 1. MODEL CONFIGURATION
# =====================================================

MODEL_CONFIG = [

    {
        "model_id": "model1_food",
        "model_name": "Food Recommendation",
        "filename": "food_recommendation_model.joblib",
        "metric": "Average Precision",
        "original_key": "original_validation_ap",
        "optimized_key": "validation_ap",
        "direction": "maximize"
    },

    {
        "model_id": "model2_compliance",
        "model_name": "Dietary Compliance",
        "filename": "dietary_compliance_model.joblib",
        "metric": "MAE",
        "original_key": "original_validation_mae",
        "optimized_key": "validation_mae",
        "direction": "minimize"
    },

    {
        "model_id": "model3_health",
        "model_name": "Health Trend Analysis",
        "filename": "health_trend_model.joblib",
        "metric": "Macro F1",
        "original_key": "original_validation_macro_f1",
        "optimized_key": "validation_macro_f1",
        "direction": "maximize"
    }

]

# =====================================================
# 2. METADATA READING FUNCTION
# =====================================================

def get_value(metadata, possible_keys):

    for key in possible_keys:

        if key in metadata:

            value = metadata[key]

            if value is not None:

                return value

    return None


def get_scores(config, metadata):

    original_keys = [config["original_key"]]

    optimized_keys = [config["optimized_key"]]

    if config["model_id"] == "model1_food":

        original_keys += [
            "original_validation_average_precision",
            "original_average_precision",
            "original_validation_score",
            "original_ap"
        ]

        optimized_keys += [
            "validation_average_precision",
            "selected_validation_ap",
            "optimized_validation_ap",
            "selected_validation_average_precision",
            "best_validation_ap",
            "selected_validation_score"
        ]

    original = get_value(
        metadata,
        original_keys
    )

    optimized = get_value(
        metadata,
        optimized_keys
    )

    if original is None or optimized is None:

        raise ValueError(
            "Missing metric metadata. "
            f"Available keys: {list(metadata.keys())}"
        )

    original = float(original)
    optimized = float(optimized)

    if not np.isfinite([original, optimized]).all():

        raise ValueError("Non-finite metric values")

    if not 0 <= original <= 1:

        raise ValueError("Invalid original score")

    if not 0 <= optimized <= 1:

        raise ValueError("Invalid optimized score")

    return original, optimized

# =====================================================
# 3. VERIFY ALL OPTIMIZED MODELS
# =====================================================

results = []
errors = []

for config in MODEL_CONFIG:

    model_id = config["model_id"]

    folder = MODEL_DIR / model_id

    model_path = folder / config["filename"]

    metadata_path = folder / "model_metadata.json"

    print("\n" + "=" * 70)
    print("VERIFYING:", config["model_name"])
    print("=" * 70)

    try:

        if not model_path.exists():

            raise FileNotFoundError(model_path)

        if not metadata_path.exists():

            raise FileNotFoundError(metadata_path)

        with open(
            metadata_path,
            encoding="utf-8"
        ) as file:

            metadata = json.load(file)

        # Load trusted local trained model

        model = joblib.load(model_path)

        if not callable(getattr(model, "predict", None)):

            raise ValueError(
                "Loaded model has no predict method"
            )

        original_score, optimized_score = get_scores(
            config,
            metadata
        )

        # Identify selected algorithm

        selected_algorithm = get_value(

            metadata,

            [
                "model_name",
                "selected_model",
                "selected_algorithm",
                "best_model",
                "algorithm"
            ]

        )

        if selected_algorithm is None:

            raise ValueError(
                "Selected algorithm missing from metadata"
            )

        # Calculate relative improvement

        if config["direction"] == "maximize":

            difference = (
                optimized_score - original_score
            )

        else:

            difference = (
                original_score - optimized_score
            )

        improvement = (

            difference / original_score * 100

            if original_score > 0

            else None

        )

        # Verify feature metadata

        feature_columns = metadata.get(
            "feature_columns", []
        )

        if not isinstance(feature_columns, list):

            raise ValueError(
                "Invalid feature metadata"
            )

        if not feature_columns:

            raise ValueError(
                "Feature columns missing"
            )

        if len(feature_columns) != len(set(feature_columns)):

            raise ValueError(
                "Duplicate feature columns"
            )

        if hasattr(model, "feature_names_in_"):

            if list(model.feature_names_in_) != feature_columns:

                raise ValueError(
                    "Model and metadata feature order mismatch"
                )

        # Check baseline performance

        baseline_passed = get_value(

            metadata,

            [
                "baseline_passed",
                "outperformed_baseline",
                "outperformed_both_baselines"
            ]

        )

        if baseline_passed is None:

            baseline_keys = {

                "model1_food": [
                    ["baseline_ap",
                     "constant_baseline_ap",
                     "baseline_average_precision"]
                ],

                "model2_compliance": [
                    ["dummy_baseline_mae"],
                    ["persistence_baseline_mae"]
                ],

                "model3_health": [
                    ["dummy_baseline_macro_f1"],
                    ["persistence_baseline_macro_f1"]
                ]

            }

            baselines = [

                get_value(metadata, keys)

                for keys in baseline_keys[model_id]

            ]

            if all(value is not None for value in baselines):

                if config["direction"] == "maximize":

                    baseline_passed = all(
                        optimized_score > float(value)
                        for value in baselines
                    )

                else:

                    baseline_passed = all(
                        optimized_score < float(value)
                        for value in baselines
                    )

        if baseline_passed not in [True, False]:

            baseline_passed = None

        # Model size

        model_size_mb = (

            model_path.stat().st_size / (1024 ** 2)

        )

        result = {

            "model_id": model_id,

            "model_name": config["model_name"],

            "original_algorithm": "random_forest",

            "selected_algorithm": str(selected_algorithm),

            "metric": config["metric"],

            "metric_direction": config["direction"],

            "original_score": original_score,

            "optimized_score": optimized_score,

            "relative_improvement_percent": improvement,

            "optimization_improved": bool(difference > 0),

            "baseline_passed": baseline_passed,

            "feature_count": len(feature_columns),

            "model_size_mb": model_size_mb,

            "model_load_verified": True,

            "fresh_holdout_evaluated": False,

            "clinical_validation": False,

            "deployment_ready": False,

            "model_path": str(model_path)

        }

        results.append(result)

        print("Selected algorithm:", selected_algorithm)
        print("Metric:", config["metric"])
        print("Original score:", round(original_score, 6))
        print("Optimized score:", round(optimized_score, 6))

        if improvement is not None:

            print(
                "Relative improvement:",
                round(improvement, 2),
                "%"
            )

        print("Feature count:", len(feature_columns))
        print("Baseline passed:", baseline_passed)
        print("Model size MB:", round(model_size_mb, 2))
        print("Model load verification: SUCCESS")

        del model

    except Exception as error:

        errors.append({

            "model_id": model_id,

            "error": str(error)

        })

        print("VERIFICATION FAILED:", error)

# =====================================================
# 4. SAVE VERIFICATION ERRORS
# =====================================================

with open(

    REPORT_DIR / "verification_errors.json",

    "w",

    encoding="utf-8"

) as file:

    json.dump(errors, file, indent=4)

if errors:

    print("\nVERIFICATION ERRORS FOUND")

    for error in errors:

        print(error)

    raise SystemExit(
        "Fix verification errors before continuing."
    )

# =====================================================
# 5. FINAL COMPARISON DATAFRAME
# =====================================================

results_df = pd.DataFrame(results)

comparison_path = (

    REPORT_DIR / "final_optimized_model_comparison.csv"

)

results_df.to_csv(

    comparison_path,

    index=False

)

display_columns = [

    "model_name",

    "selected_algorithm",

    "metric",

    "original_score",

    "optimized_score",

    "relative_improvement_percent",

    "baseline_passed"

]

print("\n" + "=" * 70)
print("FINAL MODEL PERFORMANCE COMPARISON")
print("=" * 70)

print(

    results_df[display_columns]

    .round(6)

    .to_string(index=False)

)

# =====================================================
# 6. INDIVIDUAL MODEL COMPARISON CHARTS
# =====================================================

for result in results:

    fig, ax = plt.subplots(figsize=(7, 5))

    scores = [

        result["original_score"],

        result["optimized_score"]

    ]

    bars = ax.bar(

        ["Original", "Optimized"],

        scores,

        color=["#94A3B8", "#16A34A"],

        width=0.5

    )

    ax.set_title(result["model_name"])

    ax.set_ylabel(result["metric"])

    ax.set_ylim(

        0,

        max(scores) * 1.25

    )

    for bar, score in zip(bars, scores):

        ax.text(

            bar.get_x() + bar.get_width() / 2,

            bar.get_height(),

            f"{score:.6f}",

            ha="center",

            va="bottom"

        )

    direction_text = (

        "Higher is better"

        if result["metric_direction"] == "maximize"

        else "Lower is better"

    )

    ax.set_xlabel(direction_text)

    fig.tight_layout()

    fig.savefig(

        REPORT_DIR /

        f'{result["model_id"]}_comparison.png',

        dpi=200

    )

    plt.close(fig)

# =====================================================
# 7. RELATIVE IMPROVEMENT CHART
# =====================================================

chart_df = results_df.dropna(

    subset=["relative_improvement_percent"]

)

if not chart_df.empty:

    fig, ax = plt.subplots(figsize=(10, 5))

    bars = ax.barh(

        chart_df["model_name"],

        chart_df["relative_improvement_percent"],

        color=["#16A34A" if value >= 0 else "#DC2626"
               for value in chart_df["relative_improvement_percent"]]

    )

    ax.set_title(
        "NutriCare AI - Relative Model Improvement"
    )

    ax.set_xlabel("Relative improvement (%)")

    ax.bar_label(

        bars,

        fmt="%.2f%%",

        padding=4

    )

    ax.margins(x=0.2)

    fig.tight_layout()

    fig.savefig(

        REPORT_DIR / "overall_model_improvement.png",

        dpi=200

    )

    plt.close(fig)

# =====================================================
# 8. CREATE MODEL REGISTRY
# =====================================================

registry = {

    "project": "NutriCare AI",

    "dataset_source": "NutriRecIndia19M",

    "training_data_type": "synthetic",

    "total_models": len(results),

    "models": results,

    "fresh_holdout_required": True,

    "clinical_validation": False,

    "clinical_deployment_approved": False

}

registry_path = REPORT_DIR / "model_registry.json"

with open(

    registry_path,

    "w",

    encoding="utf-8"

) as file:

    json.dump(

        registry,

        file,

        indent=4,

        allow_nan=False

    )

# =====================================================
# 9. FINAL SUMMARY
# =====================================================

improved_count = sum(

    result["optimization_improved"]

    for result in results

)

baseline_count = sum(

    result["baseline_passed"] is True

    for result in results

)

print("\n" + "=" * 70)
print("FINAL OPTIMIZATION SUMMARY")
print("=" * 70)

print("Total models:", len(results))

print("Models successfully loaded:", len(results))

print("Models improved:", improved_count)

print("Models passing baselines:", baseline_count)

print("Verification errors:", len(errors))

print("Original models preserved: NOT CHECKED")

print("Fresh holdout evaluation: PENDING")

print("Clinical validation: PENDING")

print("Clinical deployment: NOT APPROVED")

print("\nComparison report:", comparison_path)

print("Model registry:", registry_path)

print("Reports saved in:", REPORT_DIR)

print("\n" + "=" * 70)

print("FINAL OPTIMIZED MODEL COMPARISON COMPLETED")

print("=" * 70)
