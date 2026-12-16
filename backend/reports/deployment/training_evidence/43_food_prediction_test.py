import json
import joblib
import numpy as np

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    ROOT / "deployment" / "models"
    / "model1_food"
    / "food_recommendation_model.joblib"
)

model = joblib.load(MODEL_PATH)

preprocessor = model.named_steps["preprocessor"]

features = {
    "age": 35,
    "calculated_bmi": 26.5,
    "recorded_condition_count": 1,
    "condition_status_unknown": 0,
    "has_hypertension": 1,
    "has_type2_diabetes": 0,
    "has_high_cholesterol": 0,
    "has_prediabetes": 0,
    "has_anemia": 0,
    "has_obesity": 0,
    "has_lactose_intolerance": 0,
    "has_pcos": 0,
    "has_ibs": 0,
    "has_thyroid": 0,
    "has_gluten_intolerance": 0,
    "hour_sin": 0.0,
    "hour_cos": -1.0
}

# Extract valid fitted categories

for name, transformer, columns in (
    preprocessor.transformers_
):

    if name == "categorical":

        encoder = transformer.named_steps["encoder"]

        for column, categories in zip(
            columns,
            encoder.categories_
        ):

            valid = [
                value for value in categories
                if isinstance(value, str)
                and value.strip()
            ]

            if not valid:
                raise ValueError(
                    f"No valid string category: {column}"
                )

            features[column] = valid[0]

expected = set(model.feature_names_in_)

if set(features) != expected:
    raise ValueError("Feature schema mismatch")

request = {
    "synthetic_data": True,
    "features": features
}

output_dir = ROOT / "reports" / "deployment"

output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "food_test_request.json"

output_path.write_text(
    json.dumps(request, indent=4),
    encoding="utf-8"
)

print("=" * 60)
print("FOOD PREDICTION TEST REQUEST")
print("=" * 60)

print(json.dumps(request, indent=4))

print("\nTotal features:", len(features))
print("Request saved:", output_path)
print("TEST REQUEST GENERATED SUCCESSFULLY")