# =====================================================
# NUTRICARE AI - DEPLOYMENT STEP 6
# PREDICTION INPUT SCHEMA VERIFICATION
# =====================================================

from pathlib import Path
import json
import joblib

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parents[1]

MODEL_DIR = ROOT / "deployment" / "models"

REPORT_DIR = ROOT / "reports" / "deployment"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

MODELS = {
    "food_recommendation": (
        "model1_food",
        "food_recommendation_model.joblib",
        28
    ),
    "dietary_compliance": (
        "model2_compliance",
        "dietary_compliance_model.joblib",
        8
    ),
    "health_trend": (
        "model3_health",
        "health_trend_model.joblib",
        14
    )
}


def inspect_transformer(transformer):

    details = {
        "type": type(transformer).__name__
    }

    if isinstance(transformer, Pipeline):

        details["steps"] = {
            name: inspect_transformer(step)
            for name, step in transformer.steps
        }

    elif isinstance(transformer, ColumnTransformer):

        details["transformers"] = []

        for name, step, columns in transformer.transformers_:

            details["transformers"].append({
                "name": name,
                "columns": str(columns),
                "transformer": inspect_transformer(step)
            })

    elif isinstance(transformer, OneHotEncoder):

        details["category_types"] = [
            str(categories.dtype)
            for categories in transformer.categories_
        ]

        details["category_counts"] = [
            len(categories)
            for categories in transformer.categories_
        ]

        details["handle_unknown"] = (
            transformer.handle_unknown
        )

    return details


results = {}

print("=" * 65)
print("NUTRICARE AI - PREDICTION SCHEMA VERIFICATION")
print("=" * 65)

for name, config in MODELS.items():

    folder, filename, expected_count = config

    path = MODEL_DIR / folder / filename

    print("\n" + "=" * 65)
    print("MODEL:", name.upper())
    print("=" * 65)

    # Load trusted project models only.

    model = joblib.load(path)

    features = getattr(
        model,
        "feature_names_in_",
        None
    )

    if features is None and hasattr(model, "steps"):

        features = getattr(
            model.steps[0][1],
            "feature_names_in_",
            None
        )

    if features is None:
        raise ValueError(
            f"Feature names unavailable: {name}"
        )

    features = [str(x) for x in features]

    if len(features) != expected_count:
        raise ValueError(
            f"Feature count mismatch: {name}"
        )

    print("Model loading: SUCCESS")
    print("Total input features:", len(features))

    print("\nINPUT FEATURES:")

    for index, feature in enumerate(features, 1):

        print(f"{index}. {feature}")

    classes = getattr(model, "classes_", None)

    if classes is not None:

        classes = classes.tolist()

    else:

        classes = []

    schema = {
        "model_name": name,
        "feature_count": len(features),
        "input_features": features,
        "model_type": type(model).__name__,
        "predict_supported": callable(
            getattr(model, "predict", None)
        ),
        "predict_proba_supported": callable(
            getattr(model, "predict_proba", None)
        ),
        "classes": classes,
        "pipeline": inspect_transformer(model),
        "clinical_use_allowed": False
    }

    results[name] = schema

    print("\nPIPELINE DETAILS:")

    print(json.dumps(
        schema["pipeline"],
        indent=4
    ))

    print("\nClasses:", classes)

    print("Schema inspection: SUCCESS")


report = {
    "project": "NutriCare AI",
    "deployment_step": 6,
    "total_models": len(results),
    "total_input_features": sum(
        item["feature_count"]
        for item in results.values()
    ),
    "models": results,
    "model_retraining": False,
    "prediction_test_performed": False,
    "clinical_use_allowed": False,
    "schema_inspection_status": "SUCCESS"
}

report_path = (
    REPORT_DIR / "prediction_input_schema.json"
)

report_path.write_text(
    json.dumps(report, indent=4),
    encoding="utf-8"
)

print("\n" + "=" * 65)
print("FINAL PREDICTION SCHEMA SUMMARY")
print("=" * 65)

print("Models inspected:", len(results))

print(
    "Total input features:",
    report["total_input_features"]
)

print("Model retraining: False")
print("Prediction test performed: False")
print("Clinical use allowed: False")

print("Report saved:", report_path)

print("\nSCHEMA INSPECTION COMPLETED SUCCESSFULLY")