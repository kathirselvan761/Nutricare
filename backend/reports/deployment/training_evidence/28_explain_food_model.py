
from pathlib import Path
import json
import hashlib

import joblib
import numpy as np
import pandas as pd
import shap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# =====================================================
# NUTRICARE AI
# STEP 12.2 - FOOD MODEL EXPLAINABILITY
# CORRECTED VERSION
# =====================================================


# =====================================================
# 1. PROJECT CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = (
    BASE_DIR / "models" / "optimized" / "model1_food"
)

DATA_DIR = (
    BASE_DIR / "data" / "splits" / "model1_food"
)

REPORT_DIR = (
    BASE_DIR / "reports" / "xai" / "model1_food"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_PATH = (
    MODEL_DIR / "food_recommendation_model.joblib"
)

METADATA_PATH = MODEL_DIR / "model_metadata.json"

RANDOM_STATE = 42

BACKGROUND_SIZE = 50
EXPLANATION_SIZE = 100

SHAP_PERMUTATIONS = 10

ADDITIVITY_STRICT_TOLERANCE = 1e-5
ADDITIVITY_MAX_TOLERANCE = 1e-3

print("=" * 70)
print("NUTRICARE AI - FOOD MODEL EXPLAINABILITY")
print("=" * 70)


# =====================================================
# 2. HELPER FUNCTIONS
# =====================================================

def file_hash(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def save_json(data, path):

    with open(path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            allow_nan=False
        )


# =====================================================
# 3. LOAD OPTIMIZED MODEL
# =====================================================

if not MODEL_PATH.is_file():

    raise FileNotFoundError(MODEL_PATH)

if not METADATA_PATH.is_file():

    raise FileNotFoundError(METADATA_PATH)

original_hash = file_hash(MODEL_PATH)

# Load trusted locally trained model only.

model = joblib.load(MODEL_PATH)

with open(
    METADATA_PATH,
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

if hasattr(model, "feature_names_in_"):

    if list(model.feature_names_in_) != features:

        raise ValueError(
            "Model feature order mismatch"
        )

if not callable(
    getattr(model, "predict_proba", None)
):

    raise ValueError(
        "Model does not support predict_proba"
    )

print("\nMODEL INFORMATION")

print("Model type:", type(model).__name__)
print("Total input features:", len(features))
print("Model loading: SUCCESS")


# =====================================================
# 4. PREVENT TARGET LEAKAGE
# =====================================================

blocked_features = {
    "user_id",
    "ordered",
    "action",
    "final_order",
    "final_order_flag",
    "is_synthetic",
    "data_source"
}

invalid_features = [

    col for col in features

    if col.lower() in blocked_features

    or col.lower().startswith(
        ("next_", "future_", "target_")
    )
]

if invalid_features:

    raise ValueError(
        f"Potential leakage features: "
        f"{invalid_features}"
    )

print("Basic target leakage check: SUCCESS")


# =====================================================
# 5. IDENTIFY FEATURE TYPES
# =====================================================

numeric = set(
    metadata.get("numeric_features") or []
)

numeric.update(
    metadata.get("numeric_columns") or []
)

categorical = set(
    metadata.get("categorical_features") or []
)

categorical.update(
    metadata.get("categorical_columns") or []
)

if hasattr(model, "named_steps"):

    for step in model.named_steps.values():

        if hasattr(step, "transformers_"):

            for name, transformer, columns in (
                step.transformers_
            ):

                if not isinstance(
                    columns,
                    (
                        list,
                        tuple,
                        np.ndarray,
                        pd.Index
                    )
                ):

                    continue

                if not all(
                    isinstance(col, str)
                    for col in columns
                ):

                    continue

                if name.lower() in [
                    "num",
                    "numeric"
                ]:

                    numeric.update(columns)

                elif name.lower() in [
                    "cat",
                    "categorical"
                ]:

                    categorical.update(columns)

numeric.intersection_update(features)

categorical.intersection_update(features)

if numeric & categorical:

    raise ValueError(
        "Overlapping feature types"
    )

unresolved = (

    set(features)
    - numeric
    - categorical
)

if unresolved:

    raise ValueError(
        f"Unresolved feature types: "
        f"{sorted(unresolved)}"
    )

numeric = [

    col for col in features
    if col in numeric
]

categorical = [

    col for col in features
    if col in categorical
]

print("\nFEATURE INFORMATION")

print("Numeric features:", len(numeric))

print(
    "Categorical features:",
    len(categorical)
)

print("Feature verification: SUCCESS")


# =====================================================
# 6. LOAD TRAINING AND VALIDATION DATA
# =====================================================

train_path = DATA_DIR / "train.csv"

validation_path = DATA_DIR / "validation.csv"

if not train_path.is_file():

    raise FileNotFoundError(train_path)

if not validation_path.is_file():

    raise FileNotFoundError(validation_path)

required_columns = features + ["user_id"]

train = pd.read_csv(

    train_path,

    usecols=required_columns,

    low_memory=False
)

validation = pd.read_csv(

    validation_path,

    usecols=required_columns,

    low_memory=False
)

if train.empty or validation.empty:

    raise ValueError(
        "Training or validation dataset is empty"
    )

if (
    train["user_id"].isna().any()
    or validation["user_id"].isna().any()
):

    raise ValueError("Missing user IDs")

overlap = (

    set(train["user_id"])
    & set(validation["user_id"])
)

if overlap:

    raise ValueError(
        "Training-validation user overlap"
    )

print("\nDATASET INFORMATION")

print("Training rows:", len(train))

print("Validation rows:", len(validation))

print("User overlap:", len(overlap))

print("Test dataset used: NO")


# =====================================================
# 7. PREPARE MODEL INPUT
# =====================================================

def prepare_features(frame):

    X = frame[features].copy()

    for col in numeric:

        X[col] = pd.to_numeric(

            X[col],

            errors="raise"
        )

        X[col] = X[col].replace(

            [np.inf, -np.inf],

            np.nan
        )

    for col in categorical:

        X[col] = (

            X[col]

            .astype("string")

            .str.strip()

            .str.lower()

            .replace("", pd.NA)

            .fillna("unknown")

            .astype(str)
        )

    return X


background = prepare_features(

    train.sample(

        n=min(
            BACKGROUND_SIZE,
            len(train)
        ),

        random_state=RANDOM_STATE
    )
)

explanation_sample = validation.sample(

    n=min(
        EXPLANATION_SIZE,
        len(validation)
    ),

    random_state=RANDOM_STATE

).reset_index(drop=True)

X_explain = prepare_features(
    explanation_sample
)

print("\nSHAP SAMPLE INFORMATION")

print("Background rows:", len(background))

print("Explanation rows:", len(X_explain))


# =====================================================
# 8. ENCODE CATEGORICAL FEATURES
# =====================================================
# Encoding is used only for SHAP masking.
# The original trained model remains unchanged.

category_maps = {}

reverse_category_maps = {}

for col in categorical:

    combined = pd.concat(

        [
            background[col],
            X_explain[col]
        ],

        ignore_index=True
    )

    categories = sorted(

        combined.astype(str).unique().tolist()
    )

    category_maps[col] = {

        value: index

        for index, value in enumerate(
            categories
        )
    }

    reverse_category_maps[col] = {

        index: value

        for value, index in
        category_maps[col].items()
    }


def encode_frame(frame):

    encoded = frame[features].copy()

    for col in categorical:

        encoded[col] = encoded[col].map(
            category_maps[col]
        )

        if encoded[col].isna().any():

            raise ValueError(
                f"Unknown category: {col}"
            )

    return encoded.to_numpy(
        dtype=np.float64
    )


def decode_frame(values):

    array = np.asarray(
        values,
        dtype=np.float64
    )

    if array.ndim == 1:

        array = array.reshape(1, -1)

    frame = pd.DataFrame(

        array,

        columns=features
    )

    for col in categorical:

        raw_codes = frame[col].to_numpy()

        if not np.isfinite(raw_codes).all():

            raise ValueError(
                f"Invalid category codes: {col}"
            )

        if not np.equal(
            raw_codes,
            np.round(raw_codes)
        ).all():

            raise ValueError(
                f"Non-integer category codes: {col}"
            )

        codes = frame[col].astype(int)

        frame[col] = codes.map(
            reverse_category_maps[col]
        )

        if frame[col].isna().any():

            raise ValueError(
                f"Invalid encoded category: {col}"
            )

    return prepare_features(frame)


# =====================================================
# 9. POSITIVE CLASS PREDICTION FUNCTION
# =====================================================

classes = list(model.classes_)

positive_indices = [

    index

    for index, label in enumerate(classes)

    if str(label).strip().lower()

    in ["1", "1.0", "true"]
]

if len(positive_indices) != 1:

    raise ValueError(
        f"Unknown positive class: {classes}"
    )

positive_index = positive_indices[0]


def predict_probability(values):

    decoded = decode_frame(values)

    probabilities = model.predict_proba(

        decoded

    )[:, positive_index]

    probabilities = np.asarray(

        probabilities,

        dtype=np.float64
    )

    if not np.isfinite(probabilities).all():

        raise ValueError(
            "Invalid prediction probabilities"
        )

    if (
        (probabilities < 0).any()
        or (probabilities > 1).any()
    ):

        raise ValueError(
            "Probabilities outside valid range"
        )

    return probabilities


encoded_background = encode_frame(
    background
)

encoded_explain = encode_frame(
    X_explain
)

direct_predictions = np.asarray(

    model.predict_proba(
        X_explain
    )[:, positive_index],

    dtype=np.float64
)

wrapped_predictions = predict_probability(
    encoded_explain
)

wrapper_error = float(

    np.max(

        np.abs(
            direct_predictions
            - wrapped_predictions
        )
    )
)

if not np.allclose(

    direct_predictions,

    wrapped_predictions,

    atol=1e-8,

    rtol=1e-6
):

    raise ValueError(
        "SHAP wrapper prediction mismatch"
    )

print(
    "Prediction wrapper verification: SUCCESS"
)

print(
    "Wrapper maximum error:",
    wrapper_error
)


# =====================================================
# 10. GENERATE SHAP EXPLANATIONS
# =====================================================

print("\nGENERATING SHAP EXPLANATIONS...")

print("Method: Permutation SHAP")

print("Output: Ordering probability")

print("Permutations:", SHAP_PERMUTATIONS)

masker = shap.maskers.Independent(

    encoded_background,

    max_samples=BACKGROUND_SIZE
)

explainer = shap.PermutationExplainer(

    predict_probability,

    masker,

    feature_names=features,

    seed=RANDOM_STATE
)

max_evaluations = SHAP_PERMUTATIONS * (

    2 * len(features) + 1
)

shap_values = explainer(

    encoded_explain,

    max_evals=max_evaluations
)

values = np.asarray(

    shap_values.values,

    dtype=np.float64
)

base_values = np.asarray(

    shap_values.base_values,

    dtype=np.float64

).reshape(-1)

if base_values.size == 1:

    base_values = np.repeat(

        base_values,

        len(X_explain)
    )

expected_shape = (

    len(X_explain),

    len(features)
)

if values.shape != expected_shape:

    raise ValueError(

        f"Unexpected SHAP shape: "
        f"{values.shape}"
    )

if len(base_values) != len(X_explain):

    raise ValueError(
        "Unexpected SHAP base value shape"
    )

if not np.isfinite(values).all():

    raise ValueError(
        "Invalid SHAP contribution values"
    )

if not np.isfinite(base_values).all():

    raise ValueError(
        "Invalid SHAP base values"
    )

print("SHAP shape:", values.shape)

print("SHAP generation: SUCCESS")


# =====================================================
# 11. CORRECTED SHAP ADDITIVITY VERIFICATION
# =====================================================

reconstructed = (

    base_values

    + values.sum(axis=1)
)

if not np.isfinite(reconstructed).all():

    raise ValueError(
        "Invalid reconstructed predictions"
    )

repeat_predictions = predict_probability(
    encoded_explain
)

prediction_consistency_error = float(

    np.max(

        np.abs(

            repeat_predictions

            - direct_predictions
        )
    )
)

if prediction_consistency_error > 1e-6:

    raise ValueError(

        "Model prediction consistency "
        "check failed"
    )

errors = np.abs(

    reconstructed

    - direct_predictions
)

max_error = float(errors.max())

mean_error = float(errors.mean())

median_error = float(
    np.median(errors)
)

p95_error = float(
    np.percentile(errors, 95)
)

strict_pass_count = int(

    np.sum(

        errors <= ADDITIVITY_STRICT_TOLERANCE
    )
)

tolerance_pass_count = int(

    np.sum(

        errors <= ADDITIVITY_MAX_TOLERANCE
    )
)

print("\nSHAP VERIFICATION")

print(

    "Prediction consistency error:",

    prediction_consistency_error
)

print(
    "Maximum reconstruction error:",
    max_error
)

print(
    "Mean reconstruction error:",
    mean_error
)

print(
    "Median reconstruction error:",
    median_error
)

print(
    "95th percentile error:",
    p95_error
)

print(

    "Maximum error percentage points:",

    round(max_error * 100, 6)
)

print(

    "Strict tolerance:",

    ADDITIVITY_STRICT_TOLERANCE
)

print(

    "Maximum accepted tolerance:",

    ADDITIVITY_MAX_TOLERANCE
)

print(

    "Strictly passing rows:",

    strict_pass_count,

    "/",

    len(errors)
)

print(

    "Tolerance passing rows:",

    tolerance_pass_count,

    "/",

    len(errors)
)


# =====================================================
# 12. DETERMINE ADDITIVITY STATUS
# =====================================================

if max_error <= ADDITIVITY_STRICT_TOLERANCE:

    additivity_status = "STRICT_PASS"

elif max_error <= ADDITIVITY_MAX_TOLERANCE:

    additivity_status = "PASS_WITH_TOLERANCE"

else:

    additivity_status = "FAILED"

additivity_verified = (

    additivity_status != "FAILED"
)

strict_additivity_verified = (

    additivity_status == "STRICT_PASS"
)

verification_df = pd.DataFrame({

    "sample_index": np.arange(
        len(errors)
    ),

    "user_id": explanation_sample[
        "user_id"
    ].values,

    "actual_prediction": direct_predictions,

    "reconstructed_prediction": reconstructed,

    "base_probability": base_values,

    "absolute_error": errors,

    "error_percentage_points": errors * 100,

    "strict_pass": (

        errors <= ADDITIVITY_STRICT_TOLERANCE
    ),

    "tolerance_pass": (

        errors <= ADDITIVITY_MAX_TOLERANCE
    )
})

verification_df.to_csv(

    REPORT_DIR / "food_shap_additivity_check.csv",

    index=False
)

verification_report = {

    "method": "Permutation SHAP",

    "permutations": SHAP_PERMUTATIONS,

    "total_explained_rows": len(errors),

    "maximum_error": max_error,

    "mean_error": mean_error,

    "median_error": median_error,

    "p95_error": p95_error,

    "prediction_consistency_error": (
        prediction_consistency_error
    ),

    "wrapper_error": wrapper_error,

    "strict_tolerance": (
        ADDITIVITY_STRICT_TOLERANCE
    ),

    "maximum_tolerance": (
        ADDITIVITY_MAX_TOLERANCE
    ),

    "strict_pass_count": strict_pass_count,

    "tolerance_pass_count": tolerance_pass_count,

    "status": additivity_status,

    "verified_within_selected_tolerance": (
        additivity_verified
    ),

    "strict_additivity_verified": (
        strict_additivity_verified
    ),

    "exact_additivity_claimed": False,

    "clinical_validation": False
}

save_json(

    verification_report,

    REPORT_DIR / "food_additivity_report.json"
)

print(

    "SHAP additivity status:",

    additivity_status
)

if not additivity_verified:

    raise ValueError(

        "SHAP reconstruction error exceeds "
        "the maximum accepted tolerance. "
        "Review food_additivity_report.json."
    )

if additivity_status == "PASS_WITH_TOLERANCE":

    print(

        "WARNING: Approximate additivity "
        "accepted for prototype explanation only."
    )

print(
    "SHAP additivity verification: COMPLETED"
)


# =====================================================
# 13. GLOBAL FEATURE IMPORTANCE
# =====================================================

importance = pd.DataFrame({

    "feature": features,

    "mean_absolute_shap": (

        np.abs(values).mean(axis=0)
    ),

    "mean_signed_shap": (

        values.mean(axis=0)
    )
})

importance = importance.sort_values(

    "mean_absolute_shap",

    ascending=False

).reset_index(drop=True)

importance.insert(

    0,

    "rank",

    range(1, len(importance) + 1)
)

importance.to_csv(

    REPORT_DIR / "food_feature_importance.csv",

    index=False
)

print("\nTOP 10 IMPORTANT FEATURES")

print(

    importance.head(10).to_string(
        index=False
    )
)


# =====================================================
# 14. GLOBAL SHAP IMPORTANCE CHART
# =====================================================

shap.plots.bar(

    shap_values,

    max_display=15,

    show=False
)

plt.title(
    "Food Model - Global SHAP Importance"
)

plt.tight_layout()

plt.savefig(

    REPORT_DIR / "food_shap_importance.png",

    dpi=180,

    bbox_inches="tight"
)

plt.close("all")

print("Global SHAP chart: SUCCESS")


# =====================================================
# 15. NUMERIC FEATURE BEESWARM CHART
# =====================================================

numeric_indices = [

    features.index(col)

    for col in numeric
]

if numeric_indices:

    numeric_explanation = shap.Explanation(

        values=values[:, numeric_indices],

        base_values=base_values,

        data=encoded_explain[
            :, numeric_indices
        ],

        feature_names=numeric
    )

    shap.plots.beeswarm(

        numeric_explanation,

        max_display=15,

        show=False
    )

    plt.title(

        "Food Model - Numeric Feature "
        "Contributions"
    )

    plt.tight_layout()

    plt.savefig(

        REPORT_DIR / "food_shap_beeswarm.png",

        dpi=180,

        bbox_inches="tight"
    )

    plt.close("all")

    print("SHAP beeswarm chart: SUCCESS")


# =====================================================
# 16. INDIVIDUAL FOOD EXPLANATION
# =====================================================

sample_index = 0

sample_values = values[sample_index]

sample_probability = float(

    direct_predictions[sample_index]
)

sample_base = float(

    base_values[sample_index]
)

sample_reconstructed = float(

    reconstructed[sample_index]
)

sample_error = float(

    errors[sample_index]
)

local_importance = pd.DataFrame({

    "feature": features,

    "feature_value": [

        str(
            X_explain.iloc[sample_index][col]
        )

        for col in features
    ],

    "shap_value": sample_values
})

local_importance["absolute_shap"] = (

    local_importance["shap_value"].abs()
)

local_importance["direction"] = np.where(

    local_importance["shap_value"] > 0,

    "increases_order_probability",

    np.where(

        local_importance["shap_value"] < 0,

        "decreases_order_probability",

        "no_contribution"
    )
)

local_importance = local_importance.sort_values(

    "absolute_shap",

    ascending=False
)

local_importance.to_csv(

    REPORT_DIR / "food_local_explanation.csv",

    index=False
)


# =====================================================
# 17. INDIVIDUAL SHAP WATERFALL CHART
# =====================================================

local_explanation = shap.Explanation(

    values=sample_values,

    base_values=sample_base,

    data=X_explain.iloc[
        sample_index
    ].to_numpy(dtype=object),

    feature_names=features
)

shap.plots.waterfall(

    local_explanation,

    max_display=15,

    show=False
)

plt.title(
    "Food Model - Individual Explanation"
)

plt.tight_layout()

plt.savefig(

    REPORT_DIR / "food_shap_waterfall.png",

    dpi=180,

    bbox_inches="tight"
)

plt.close("all")

print("SHAP waterfall chart: SUCCESS")


# =====================================================
# 18. INDIVIDUAL EXPLANATION JSON
# =====================================================

positive_factors = local_importance[

    local_importance["shap_value"] > 0

].head(5)

negative_factors = local_importance[

    local_importance["shap_value"] < 0

].head(5)

explanation_report = {

    "project": "NutriCare AI",

    "model": "model1_food",

    "algorithm": "LightGBM",

    "explanation_method": "Permutation SHAP",

    "prediction_type": "food_order_probability",

    "sample_index": sample_index,

    "user_id": str(

        explanation_sample.iloc[
            sample_index
        ]["user_id"]
    ),

    "base_probability": sample_base,

    "predicted_order_probability": (
        sample_probability
    ),

    "reconstructed_probability": (
        sample_reconstructed
    ),

    "reconstruction_error": sample_error,

    "additivity_status": additivity_status,

    "positive_factors": (

        positive_factors.to_dict(
            orient="records"
        )
    ),

    "negative_factors": (

        negative_factors.to_dict(
            orient="records"
        )
    ),

    "is_synthetic": True,

    "clinical_recommendation": False,

    "nutrition_safety_verified": False,

    "disclaimer": (

        "SHAP explains the model's ordering "
        "prediction, not medical suitability "
        "or disease causation."
    )
}

save_json(

    explanation_report,

    REPORT_DIR / "food_explanation.json"
)

print("\nINDIVIDUAL FOOD EXPLANATION")

print(

    "Base probability:",

    round(sample_base, 6)
)

print(

    "Predicted order probability:",

    round(sample_probability, 6)
)

print(

    "Reconstructed probability:",

    round(sample_reconstructed, 6)
)

print(

    "Reconstruction error:",

    sample_error
)

print("\nTOP CONTRIBUTING FEATURES")

print(

    local_importance.head(10).to_string(
        index=False
    )
)


# =====================================================
# 19. SAVE ALL SHAP CONTRIBUTIONS
# =====================================================

contributions = pd.DataFrame(

    values,

    columns=[

        f"shap_{col}"

        for col in features
    ]
)

contributions.insert(

    0,

    "sample_index",

    np.arange(len(X_explain))
)

contributions.insert(

    1,

    "user_id",

    explanation_sample["user_id"].values
)

contributions["base_probability"] = (

    base_values
)

contributions["predicted_order_probability"] = (

    direct_predictions
)

contributions["reconstructed_probability"] = (

    reconstructed
)

contributions["reconstruction_error"] = (

    errors
)

contributions["is_synthetic"] = True

contributions.to_csv(

    REPORT_DIR / "food_shap_values.csv",

    index=False
)


# =====================================================
# 20. VERIFY ORIGINAL MODEL FILE UNCHANGED
# =====================================================

current_hash = file_hash(MODEL_PATH)

model_unchanged = (

    current_hash == original_hash
)

if not model_unchanged:

    raise ValueError(

        "Original model file unexpectedly changed"
    )

print("\nMODEL INTEGRITY VERIFICATION")

print("Model file unchanged: YES")


# =====================================================
# 21. FINAL XAI SUMMARY REPORT
# =====================================================

summary = {

    "project": "NutriCare AI",

    "model_id": "model1_food",

    "algorithm": "LightGBM",

    "explanation_method": "Permutation SHAP",

    "dataset_source": "NutriRecIndia19M",

    "dataset_type": "synthetic",

    "total_features": len(features),

    "numeric_features": len(numeric),

    "categorical_features": len(categorical),

    "background_rows": len(background),

    "explained_rows": len(X_explain),

    "shap_permutations": SHAP_PERMUTATIONS,

    "max_evaluations": max_evaluations,

    "top_features": (

        importance.head(10).to_dict(
            orient="records"
        )
    ),

    "maximum_additivity_error": max_error,

    "additivity_mean_error": mean_error,

    "additivity_median_error": median_error,

    "additivity_p95_error": p95_error,

    "additivity_status": additivity_status,

    "additivity_verified": additivity_verified,

    "strict_additivity_verified": (
        strict_additivity_verified
    ),

    "additivity_strict_tolerance": (
        ADDITIVITY_STRICT_TOLERANCE
    ),

    "additivity_max_tolerance": (
        ADDITIVITY_MAX_TOLERANCE
    ),

    "strict_pass_count": strict_pass_count,

    "tolerance_pass_count": tolerance_pass_count,

    "prediction_wrapper_verified": True,

    "prediction_consistency_error": (
        prediction_consistency_error
    ),

    "model_file_unchanged": model_unchanged,

    "model_sha256": original_hash,

    "model_retraining": False,

    "test_data_used": False,

    "fresh_independent_holdout": False,

    "clinical_validation": False,

    "clinical_deployment_approved": False,

    "status": (

        "SUCCESS"

        if strict_additivity_verified

        else "SUCCESS_WITH_TOLERANCE"
    )
}

save_json(

    summary,

    REPORT_DIR / "food_xai_summary.json"
)


# =====================================================
# 22. FINAL TERMINAL SUMMARY
# =====================================================

print("\n" + "=" * 70)

print("FINAL FOOD MODEL XAI SUMMARY")

print("=" * 70)

print("Model: Optimized LightGBM")

print("Explanation method: Permutation SHAP")

print("Total features:", len(features))

print("Numeric features:", len(numeric))

print(
    "Categorical features:",
    len(categorical)
)

print("Background rows:", len(background))

print("Explained rows:", len(X_explain))

print("SHAP permutations:", SHAP_PERMUTATIONS)

print("Global explanation: SUCCESS")

print("Individual explanation: SUCCESS")

print("Prediction wrapper verification: SUCCESS")

print(

    "SHAP additivity verification:",

    additivity_status
)

print(

    "Maximum additivity error:",

    max_error
)

print(

    "Mean additivity error:",

    mean_error
)

print(

    "Strictly passing rows:",

    strict_pass_count,

    "/",

    len(errors)
)

print(

    "Tolerance passing rows:",

    tolerance_pass_count,

    "/",

    len(errors)
)

print("Model file unchanged: YES")

print("Model retraining: NO")

print("Test data used: NO")

print("Fresh independent holdout: PENDING")

print("Clinical validation: PENDING")

print("Clinical deployment: NOT APPROVED")

print("Reports saved:", REPORT_DIR)

print("\n" + "=" * 70)

print("FOOD MODEL SHAP EXPLAINABILITY COMPLETED")

print("=" * 70)
