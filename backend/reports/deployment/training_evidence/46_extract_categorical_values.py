
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

# ==================================================
# PROJECT PATHS
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

MODELS_DIR = ROOT / "deployment" / "models"

OUTPUT_DIR = ROOT / "reports" / "deployment"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ==================================================
# MODEL CONFIGURATION
# ==================================================

MODEL_CONFIG = {
    "food_recommendation": {
        "path": MODELS_DIR
        / "model1_food"
        / "food_recommendation_model.joblib",

        "expected_categories": {
            "gender": 3,
            "activity_level": 4,
            "fitness_goal": 5,
            "dietary_restrictions": 116,
            "allergies": 39,
            "cuisine_preferences": 3451,
            "dish_name": 58,
            "cuisine_type": 12,
            "context_time_of_day": 17,
            "context_day": 7,
            "context_season": 8
        }
    },

    "dietary_compliance": {
        "path": MODELS_DIR
        / "model2_compliance"
        / "dietary_compliance_model.joblib",

        "expected_categories": {}
    },

    "health_trend": {
        "path": MODELS_DIR
        / "model3_health"
        / "health_trend_model.joblib",

        "expected_categories": {
            "health_trend": 3
        }
    }
}


# ==================================================
# JSON SERIALIZATION
# ==================================================

def serialize(value):

    if isinstance(value, np.generic):
        value = value.item()

    if value is None or pd.isna(value):
        return None

    return value


# ==================================================
# EXTRACT FITTED CATEGORICAL VALUES
# ==================================================

def extract_categories(model_name, config):

    model_path = config["path"]

    print("\n" + "=" * 65)
    print("MODEL:", model_name.upper())
    print("=" * 65)

    if not model_path.exists():
        raise FileNotFoundError(model_path)

    # Load only our trusted trained model.
    pipeline = joblib.load(model_path)

    print("Model loading: SUCCESS")

    preprocessor = pipeline.named_steps["preprocessor"]

    result = {
        "model_name": model_name,
        "categorical_feature_count": 0,
        "categorical_features": {}
    }

    for name, transformer, columns in \
            preprocessor.transformers_:

        if name == "remainder":
            continue

        if isinstance(transformer, str):
            continue

        steps = getattr(transformer, "named_steps", {})

        for step_name, step in steps.items():

            if not hasattr(step, "categories_"):
                continue

            encoder = step

            if len(columns) != len(encoder.categories_):
                raise ValueError(
                    "Encoder feature count mismatch"
                )

            for column, categories in zip(
                columns,
                encoder.categories_
            ):

                values = [
                    serialize(value)
                    for value in categories
                ]

                expected = config[
                    "expected_categories"
                ].get(column)

                actual = len(values)

                status = (
                    "PASS"
                    if expected == actual
                    else "MISMATCH"
                )

                result["categorical_features"][column] = {
                    "feature_name": column,
                    "encoder_type": type(encoder).__name__,
                    "dtype": str(categories.dtype),
                    "category_count": actual,
                    "expected_category_count": expected,
                    "verification_status": status,
                    "handle_unknown": encoder.handle_unknown,
                    "accepted_fitted_values": values
                }

                print(f"\nFeature: {column}")
                print(f"Expected categories: {expected}")
                print(f"Actual categories: {actual}")
                print(f"Verification: {status}")

                # Avoid printing thousands of values.
                if actual <= 20:
                    print("Values:", values)
                else:
                    print("First 10 values:", values[:10])
                    print("Full values saved in JSON")

    result["categorical_feature_count"] = len(
        result["categorical_features"]
    )

    expected_features = set(
        config["expected_categories"]
    )

    actual_features = set(
        result["categorical_features"]
    )

    if expected_features != actual_features:
        raise ValueError(
            f"Categorical feature mismatch: {model_name}"
        )

    for feature in result["categorical_features"].values():

        if feature["verification_status"] != "PASS":
            raise ValueError(
                "Category count verification failed: "
                + feature["feature_name"]
            )

    if result["categorical_feature_count"] == 0:
        print("No categorical features.")

    output_file = (
        OUTPUT_DIR / f"{model_name}_categorical_values.json"
    )

    output_file.write_text(
        json.dumps(
            result,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    print("\nExported:", output_file)

    return result


# ==================================================
# MAIN EXECUTION
# ==================================================

def main():

    print("=" * 65)
    print("NUTRICARE AI - TASK A")
    print("EXACT FITTED CATEGORICAL VALUE EXTRACTION")
    print("=" * 65)

    output = {
        "project": "NutriCare AI",
        "api_version": "1.1.0",
        "source": "Actual fitted Joblib encoder.categories_",
        "manual_one_hot_encoding_required": False,
        "clinical_use_allowed": False,
        "models": {}
    }

    for model_name, config in MODEL_CONFIG.items():

        output["models"][model_name] = extract_categories(
            model_name,
            config
        )

    total_features = sum(
        model["categorical_feature_count"]
        for model in output["models"].values()
    )

    total_categories = sum(
        feature["category_count"]
        for model in output["models"].values()
        for feature in model["categorical_features"].values()
    )

    output["total_models"] = len(output["models"])
    output["total_categorical_features"] = total_features
    output["total_fitted_category_entries"] = total_categories

    output["extraction_status"] = "SUCCESS"

    final_file = (
        OUTPUT_DIR / "complete_categorical_values.json"
    )

    final_file.write_text(
        json.dumps(
            output,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    print("\n" + "=" * 65)
    print("TASK A - EXTRACTION SUCCESSFUL")
    print("=" * 65)

    print("Total models:", len(output["models"]))
    print("Total categorical features:", total_features)
    print("Total category entries:", total_categories)
    print("Category count verification: PASS")
    print("Model retraining: NO")
    print("Model modification: NO")
    print("Manual encoding required: NO")
    print("Output:", final_file)

    print("=" * 65)


if __name__ == "__main__":
    main()
