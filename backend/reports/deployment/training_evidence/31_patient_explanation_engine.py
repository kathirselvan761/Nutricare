
from pathlib import Path
import argparse
import hashlib
import json
import re

import joblib
import numpy as np
import pandas as pd
import shap


# ==========================================================
# NUTRICARE AI
# STEP 12.5 - PATIENT LEVEL EXPLANATION ENGINE
# ==========================================================


# ==========================================================
# 1. PROJECT CONFIGURATION
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE / "models" / "optimized"

SPLIT_DIR = BASE / "data" / "splits"

OUT = BASE / "reports" / "xai" / "patient_explanations"

OUT.mkdir(parents=True, exist_ok=True)

SEED = 42

BACKGROUND_SIZE = 50

PERMUTATIONS = 10

TOP_FACTORS = 5

STRICT_TOLERANCE = 1e-5

MAX_TOLERANCE = 1e-3

EXPECTED_HEALTH_CLASSES = {
    "improving",
    "stable",
    "declining"
}


# ==========================================================
# 2. MODEL CONFIGURATION
# ==========================================================

CONFIG = {

    "model1_food": {

        "filename": "food_recommendation_model.joblib",

        "name": "Food Preference Ranking",

        "target": "ordered",

        "type": "binary",

        "expected_features": 28,

        "expected_numeric": 17,

        "expected_categorical": 11
    },

    "model2_compliance": {

        "filename": "dietary_compliance_model.joblib",

        "name": "Dietary Compliance Prediction",

        "target": "next_week_compliance",

        "type": "regression",

        "expected_features": 8,

        "expected_numeric": 8,

        "expected_categorical": 0
    },

    "model3_health": {

        "filename": "health_trend_model.joblib",

        "name": "Health Trend Prediction",

        "target": "next_quarter_health_trend",

        "type": "multiclass",

        "expected_features": 14,

        "expected_numeric": 13,

        "expected_categorical": 1
    }
}


# ==========================================================
# 3. SIMPLE ENGLISH FEATURE NAMES
# ==========================================================

FEATURE_LABELS = {

    "age": "Age",

    "age_group": "Age group",

    "gender": "Gender",

    "sex": "Sex",

    "bmi": "Body mass index",

    "current_bmi": "Current body mass index",

    "bmi_change": "Recorded change in body mass index",

    "bmi_category": "Body mass index category",

    "calories": "Estimated food calories",

    "protein_g": "Estimated protein content",

    "carbs_g": "Estimated carbohydrate content",

    "fat_g": "Estimated fat content",

    "fiber_g": "Estimated fibre content",

    "gi_score": "Estimated glycemic index",

    "cuisine_type": "Cuisine type",

    "meal_occasion": "Meal type",

    "dish_name": "Food name",

    "health_compliance_rate": "Current dietary consistency",

    "previous_week_compliance": "Previous week's dietary consistency",

    "compliance_rolling_3weeks": "Three-week dietary consistency",

    "compliance_rolling_4weeks": "Four-week dietary consistency",

    "compliance_std_4weeks": "Variation in dietary consistency",

    "weekly_compliance_change": "Weekly change in dietary consistency",

    "nutritional_gap_score": "Recorded nutrition gap score",

    "compliance_rate": "Recorded dietary consistency",

    "compliance_improvement": "Recorded change in dietary consistency",

    "condition_severity_change": "Recorded condition severity change",

    "health_trend": "Previous recorded health trend",

    "has_hypertension": "Recorded high blood pressure condition",

    "has_type2_diabetes": "Recorded type 2 diabetes condition",

    "has_high_cholesterol": "Recorded high cholesterol condition",

    "has_prediabetes": "Recorded prediabetes condition",

    "has_anemia": "Recorded anemia condition",

    "has_obesity": "Recorded obesity condition",

    "has_lactose_intolerance": "Recorded lactose intolerance",

    "has_pcos": "Recorded PCOS condition",

    "has_ibs": "Recorded irritable bowel syndrome",

    "has_thyroid": "Recorded thyroid condition",

    "has_gluten_intolerance": "Recorded gluten intolerance",

    "recorded_condition_count": "Number of recorded health conditions",

    "activity_level": "Physical activity level",

    "sleep_hours": "Recorded sleep duration",

    "month": "Month of the year",

    "week_of_year": "Week of the year",

    "hour_sin": "Meal time pattern",

    "hour_cos": "Meal time pattern"
}


# ==========================================================
# 4. HELPER FUNCTIONS
# ==========================================================

def file_hash(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def save_json(path, data):

    path.write_text(
        json.dumps(
            data,
            indent=2,
            allow_nan=False
        ),
        encoding="utf-8"
    )


def get_list(metadata, keys):

    for key in keys:

        value = metadata.get(key)

        if isinstance(value, list):

            return value

    return None


def safe_value(value):

    if pd.isna(value):

        return None

    if isinstance(value, np.generic):

        return value.item()

    return value


def feature_label(feature):

    return FEATURE_LABELS.get(
        feature,
        feature.replace("_", " ").capitalize()
    )


def percentage(value):

    return round(float(value) * 100, 2)


# ==========================================================
# 5. RESOLVE MODEL CLASS LABELS
# ==========================================================

def resolve_health_classes(model, metadata):

    raw_classes = list(
        getattr(model, "classes_", [])
    )

    labels = [
        str(value).strip().lower()
        for value in raw_classes
    ]

    if (
        len(labels) == 3
        and set(labels) == EXPECTED_HEALTH_CLASSES
    ):

        return labels

    mapping_keys = [

        "id_to_label",

        "class_mapping",

        "label_mapping",

        "class_to_label",

        "label_to_id",

        "label_to_class"
    ]

    for key in mapping_keys:

        mapping = metadata.get(key)

        if not isinstance(mapping, dict):

            continue

        forward = {
            str(k): str(v).strip().lower()
            for k, v in mapping.items()
        }

        reverse = {
            str(v): str(k).strip().lower()
            for k, v in mapping.items()
        }

        for candidate in (forward, reverse):

            resolved = [
                candidate.get(str(value))
                for value in raw_classes
            ]

            if (
                len(resolved) == 3
                and set(resolved) == EXPECTED_HEALTH_CLASSES
            ):

                return resolved

    for key in [

        "class_names",

        "target_classes",

        "label_encoder_classes"
    ]:

        names = metadata.get(key)

        if not isinstance(names, list):

            continue

        try:

            indices = [
                int(value)
                for value in raw_classes
            ]

            if sorted(indices) != [0, 1, 2]:

                continue

            resolved = [
                str(names[index]).strip().lower()
                for index in indices
            ]

            if set(resolved) == EXPECTED_HEALTH_CLASSES:

                return resolved

        except (ValueError, TypeError, IndexError):

            continue

    raise ValueError(
        "Health class mapping could not be verified."
    )


# ==========================================================
# 6. LOAD AND VERIFY MODELS
# ==========================================================

def load_model_bundle(model_id):

    config = CONFIG[model_id]

    model_path = (
        MODEL_DIR
        / model_id
        / config["filename"]
    )

    metadata_path = (
        MODEL_DIR
        / model_id
        / "model_metadata.json"
    )

    train_path = (
        SPLIT_DIR
        / model_id
        / "train.csv"
    )

    validation_path = (
        SPLIT_DIR
        / model_id
        / "validation.csv"
    )

    required_files = [

        model_path,

        metadata_path,

        train_path,

        validation_path
    ]

    for path in required_files:

        if not path.is_file():

            raise FileNotFoundError(path)

    original_hash = file_hash(model_path)

    # Load only trusted locally trained model files.

    model = joblib.load(model_path)

    metadata = json.loads(
        metadata_path.read_text(
            encoding="utf-8"
        )
    )

    features = get_list(
        metadata,
        [
            "feature_columns",
            "input_features",
            "features",
            "feature_names"
        ]
    )

    fitted_features = getattr(
        model,
        "feature_names_in_",
        None
    )

    if features is None and fitted_features is not None:

        features = list(fitted_features)

    if not features:

        raise ValueError(
            f"{model_id}: Feature metadata unavailable"
        )

    if (
        len(features) != config["expected_features"]
        or len(set(features)) != len(features)
    ):

        raise ValueError(
            f"{model_id}: Invalid feature count"
        )

    if fitted_features is not None:

        if list(fitted_features) != features:

            raise ValueError(
                f"{model_id}: Feature order mismatch"
            )

    forbidden = {
        "user_id",
        config["target"]
    }

    if forbidden.intersection(features):

        raise ValueError(
            f"{model_id}: Target or user ID leakage"
        )

    train = pd.read_csv(
        train_path,
        usecols=features + ["user_id"],
        dtype={"user_id": "string"},
        low_memory=False
    )

    validation = pd.read_csv(
        validation_path,
        dtype={"user_id": "string"},
        low_memory=False
    )

    required_columns = set(
        features + ["user_id"]
    )

    if not required_columns.issubset(
        validation.columns
    ):

        raise ValueError(
            f"{model_id}: Validation columns missing"
        )

    for frame in (train, validation):

        if frame.empty:

            raise ValueError(
                f"{model_id}: Empty dataset"
            )

        if (
            frame.user_id.isna().any()
            or frame.user_id.str.strip().eq("").any()
        ):

            raise ValueError(
                f"{model_id}: Missing user IDs"
            )

    overlap = (
        set(train.user_id)
        & set(validation.user_id)
    )

    if overlap:

        raise ValueError(
            f"{model_id}: Train-validation user overlap"
        )

    numeric = get_list(
        metadata,
        [
            "numeric_features",
            "numerical_features",
            "numeric_columns",
            "numerical_columns"
        ]
    )

    categorical = get_list(
        metadata,
        [
            "categorical_features",
            "categorical_columns",
            "category_columns"
        ]
    )

    if numeric is None and categorical is None:

        numeric = [
            col for col in features
            if pd.api.types.is_numeric_dtype(train[col])
        ]

        categorical = [
            col for col in features
            if col not in numeric
        ]

    elif numeric is None:

        numeric = [
            col for col in features
            if col not in categorical
        ]

    elif categorical is None:

        categorical = [
            col for col in features
            if col not in numeric
        ]

    if (

        set(numeric) & set(categorical)

        or set(numeric) | set(categorical) != set(features)

        or len(numeric) != config["expected_numeric"]

        or len(categorical) != config["expected_categorical"]
    ):

        raise ValueError(
            f"{model_id}: Unresolved feature types"
        )

    bundle = {

        "id": model_id,

        "config": config,

        "model": model,

        "metadata": metadata,

        "features": features,

        "numeric": numeric,

        "categorical": categorical,

        "train": train,

        "validation": validation,

        "model_path": model_path,

        "original_hash": original_hash
    }

    print(
        f"{model_id}: Model loading SUCCESS"
    )

    print("Input features:", len(features))

    print("Numeric features:", len(numeric))

    print("Categorical features:", len(categorical))

    print("Training users:", train.user_id.nunique())

    print(
        "Validation users:",
        validation.user_id.nunique()
    )

    print("User overlap: 0")

    return bundle


# ==========================================================
# 7. IDENTIFY COMMON SYNTHETIC PATIENT
# ==========================================================

def select_patient(bundles, requested_id=None):

    user_sets = []

    for bundle in bundles.values():

        user_sets.append(
            set(bundle["validation"].user_id)
        )

    common_users = set.intersection(*user_sets)

    print("\nPATIENT AVAILABILITY")

    print(
        "Common validation users:",
        len(common_users)
    )

    if requested_id is not None:

        if not requested_id.startswith("SU"):

            raise ValueError(
                "Only synthetic demo user IDs are supported."
            )

        if not any(
            requested_id in users
            for users in user_sets
        ):

            raise ValueError(
                "Requested user is not available "
                "in validation datasets."
            )

        return requested_id

    synthetic_users = sorted(
        user for user in common_users
        if str(user).startswith("SU")
    )

    if not synthetic_users:

        raise ValueError(
            "No common synthetic validation user found."
        )

    return synthetic_users[0]


# ==========================================================
# 8. PREPARE MODEL INPUT
# ==========================================================

def prepare_input(frame, bundle):

    result = frame[
        bundle["features"]
    ].copy()

    for col in bundle["numeric"]:

        result[col] = (

            pd.to_numeric(
                result[col],
                errors="raise"
            )

            .replace(
                [np.inf, -np.inf],
                np.nan
            )

            .astype("float64")
        )

    for col in bundle["categorical"]:

        result[col] = result[col].astype(object)

        result[col] = result[col].where(
            result[col].notna(),
            np.nan
        )

    return result.reset_index(drop=True)


# ==========================================================
# 9. SELECT PATIENT RECORD
# ==========================================================

def select_patient_record(bundle, patient_id):

    frame = bundle["validation"]

    records = frame[
        frame["user_id"] == patient_id
    ].copy()

    if records.empty:

        return None, None

    model_id = bundle["id"]

    if model_id == "model2_compliance":

        time_columns = [

            "week_timestamp",

            "week_start_date"
        ]

    elif model_id == "model3_health":

        time_columns = [

            "quarter_start"
        ]

    else:

        time_columns = [

            "timestamp",

            "interaction_timestamp",

            "event_timestamp",

            "session_timestamp"
        ]

    for col in time_columns:

        if col not in records.columns:

            continue

        timestamps = pd.to_datetime(
            records[col],
            errors="coerce",
            utc=True
        )

        if timestamps.notna().any():

            index = timestamps.idxmax()

            return (

                records.loc[[index]],

                timestamps.loc[index].isoformat()
            )

    # No reliable timestamp:
    # use the first available record as a demo.

    return records.iloc[[0]], None


# ==========================================================
# 10. PREDICTION OUTPUT WRAPPER
# ==========================================================

def predict_output(bundle, frame):

    model = bundle["model"]

    kind = bundle["config"]["type"]

    if kind == "regression":

        output = np.asarray(
            model.predict(frame),
            dtype=np.float64
        ).reshape(-1, 1)

        if (
            (output < 0).any()
            or (output > 1).any()
        ):

            raise ValueError(
                "Compliance prediction outside [0, 1]"
            )

    else:

        probabilities = np.asarray(
            model.predict_proba(frame),
            dtype=np.float64
        )

        if probabilities.ndim != 2:

            raise ValueError(
                "Invalid probability output shape"
            )

        if not np.allclose(
            probabilities.sum(axis=1),
            1.0,
            atol=1e-6,
            rtol=0
        ):

            raise ValueError(
                "Class probabilities do not sum to one"
            )

        if kind == "binary":

            classes = list(model.classes_)

            matches = [

                index

                for index, value in enumerate(classes)

                if str(value) in {"1", "1.0", "True"}
            ]

            if len(matches) != 1:

                raise ValueError(
                    "Positive ordering class not verified"
                )

            output = probabilities[
                :, matches[0]
            ].reshape(-1, 1)

        else:

            if probabilities.shape[1] != 3:

                raise ValueError(
                    "Expected three health classes"
                )

            output = probabilities

    if not np.isfinite(output).all():

        raise ValueError(
            "Nonfinite model predictions"
        )

    if (
        (output < -1e-6).any()
        or (output > 1 + 1e-6).any()
    ):

        raise ValueError(
            "Prediction outside valid range"
        )

    return output


# ==========================================================
# 11. REVERSIBLE SHAP ENCODING
# ==========================================================

def create_shap_wrapper(bundle, background, X):

    features = bundle["features"]

    categorical = bundle["categorical"]

    maps = {}

    reverse_maps = {}

    for col in categorical:

        combined = pd.concat([
            background[col],
            X[col]
        ])

        unique = list(
            pd.unique(combined.dropna())
        )

        maps[col] = {
            value: index
            for index, value in enumerate(unique)
        }

        reverse_maps[col] = {
            index: value
            for value, index in maps[col].items()
        }

    def encode(frame):

        result = frame.copy()

        for col in categorical:

            mapped = result[col].map(maps[col])

            unknown = (
                result[col].notna()
                & mapped.isna()
            )

            if unknown.any():

                raise ValueError(
                    f"Unknown category: {col}"
                )

            result[col] = mapped.fillna(-1)

        return result[features].to_numpy(
            dtype=np.float64
        )

    def decode(values):

        result = pd.DataFrame(

            np.asarray(
                values,
                dtype=np.float64
            ).reshape(
                -1,
                len(features)
            ),

            columns=features
        )

        for col in categorical:

            decoded = []

            for value in result[col]:

                if np.isnan(value) or value == -1:

                    decoded.append(np.nan)

                    continue

                code = int(value)

                if (
                    code != value
                    or code not in reverse_maps[col]
                ):

                    raise ValueError(
                        f"Invalid category code: {col}"
                    )

                decoded.append(
                    reverse_maps[col][code]
                )

            result[col] = pd.Series(
                decoded,
                dtype=object
            )

        return result[features]

    def predict(values):

        return predict_output(
            bundle,
            decode(values)
        )

    return encode, predict


# ==========================================================
# 12. GENERATE PATIENT SHAP EXPLANATION
# ==========================================================

def explain_patient(bundle, patient_record):

    X = prepare_input(
        patient_record,
        bundle
    )

    background = prepare_input(

        bundle["train"].sample(

            min(
                BACKGROUND_SIZE,
                len(bundle["train"])
            ),

            random_state=SEED
        ),

        bundle
    )

    encode, predict = create_shap_wrapper(
        bundle,
        background,
        X
    )

    X_encoded = encode(X)

    background_encoded = encode(background)

    direct = predict_output(bundle, X)

    wrapped = predict(X_encoded)

    if not np.allclose(
        direct,
        wrapped,
        atol=1e-8,
        rtol=1e-6
    ):

        raise ValueError(
            "Prediction wrapper mismatch"
        )

    if not np.allclose(

        predict_output(bundle, background),

        predict(background_encoded),

        atol=1e-8,

        rtol=1e-6
    ):

        raise ValueError(
            "Background wrapper mismatch"
        )

    masker = shap.maskers.Independent(

        background_encoded,

        max_samples=BACKGROUND_SIZE
    )

    explainer = shap.PermutationExplainer(

        predict,

        masker,

        feature_names=bundle["features"],

        seed=SEED
    )

    explanation = explainer(

        X_encoded,

        max_evals=PERMUTATIONS * (
            2 * len(bundle["features"]) + 1
        )
    )

    values = np.asarray(
        explanation.values,
        dtype=np.float64
    )

    bases = np.asarray(
        explanation.base_values,
        dtype=np.float64
    )

    if values.ndim == 2:

        values = values[:, :, np.newaxis]

    bases = bases.reshape(
        1,
        -1
    )

    expected_shape = (

        1,

        len(bundle["features"]),

        direct.shape[1]
    )

    if values.shape != expected_shape:

        raise ValueError(
            f"Unexpected SHAP shape: {values.shape}"
        )

    if bases.shape != direct.shape:

        raise ValueError(
            "Unexpected SHAP base shape"
        )

    if (
        not np.isfinite(values).all()
        or not np.isfinite(bases).all()
    ):

        raise ValueError(
            "Nonfinite SHAP values"
        )

    reconstructed = (
        bases + values.sum(axis=1)
    )

    max_error = float(

        np.max(
            np.abs(
                reconstructed - direct
            )
        )
    )

    if max_error <= STRICT_TOLERANCE:

        status = "STRICT_PASS"

    elif max_error <= MAX_TOLERANCE:

        status = "PASS_WITH_TOLERANCE"

    else:

        raise ValueError(
            f"SHAP additivity failed: {max_error}"
        )

    if not np.allclose(

        predict(X_encoded),

        direct,

        atol=1e-6,

        rtol=0
    ):

        raise ValueError(
            "Prediction consistency verification failed"
        )

    return {

        "input": X,

        "prediction": direct[0],

        "shap_values": values[0],

        "base_values": bases[0],

        "reconstructed": reconstructed[0],

        "max_error": max_error,

        "status": status
    }


# ==========================================================
# 13. GENERATE SIMPLE ENGLISH FACTORS
# ==========================================================

def build_factors(bundle, result, output_index):

    factors = []

    X = result["input"]

    for index, feature in enumerate(
        bundle["features"]
    ):

        contribution = float(

            result["shap_values"][
                index,
                output_index
            ]
        )

        value = safe_value(
            X.iloc[0][feature]
        )

        label = feature_label(feature)

        if contribution > 0:

            direction = "increases_prediction"

            direction_text = "increased"

        elif contribution < 0:

            direction = "decreases_prediction"

            direction_text = "decreased"

        else:

            direction = "no_contribution"

            direction_text = "did not change"

        if value is None:

            display_value = "missing"

        else:

            display_value = str(value)

        sentence = (

            f"{label} ({display_value}) "

            f"{direction_text} the model estimate "

            f"by {abs(contribution) * 100:.2f} "

            "percentage points relative to its baseline."
        )

        factors.append({

            "feature": feature,

            "display_name": label,

            "value": value,

            "shap_value": contribution,

            "contribution_percentage_points": round(
                contribution * 100,
                4
            ),

            "direction": direction,

            "explanation": sentence
        })

    factors.sort(

        key=lambda item: abs(
            item["shap_value"]
        ),

        reverse=True
    )

    positive = [

        item for item in factors

        if item["shap_value"] > 0
    ][:TOP_FACTORS]

    negative = [

        item for item in factors

        if item["shap_value"] < 0
    ][:TOP_FACTORS]

    return factors, positive, negative


# ==========================================================
# 14. BUILD FOOD MODEL EXPLANATION
# ==========================================================

def build_food_output(bundle, record, result):

    factors, positive, negative = build_factors(
        bundle,
        result,
        0
    )

    food_name = None

    for col in [

        "dish_name",

        "food_name",

        "dish_shown",

        "recommended_dish",

        "dish"
    ]:

        if col in record.columns:

            value = record.iloc[0][col]

            if pd.notna(value):

                food_name = str(value)

                break

    return {

        "status": "SUCCESS",

        "model": "Optimized LightGBM",

        "prediction_type": "food_ordering_probability",

        "food_name": food_name,

        "ordering_probability": float(
            result["prediction"][0]
        ),

        "ordering_probability_percent": percentage(
            result["prediction"][0]
        ),

        "base_probability": float(
            result["base_values"][0]
        ),

        "summary": (

            "The model estimates how likely this "

            "food candidate is to be ordered. "

            "This does not measure medical suitability."
        ),

        "positive_factors": positive,

        "negative_factors": negative,

        "all_factors": factors,

        "nutrition_verified": False,

        "allergy_check_completed": False,

        "medical_suitability_verified": False,

        "food_recommendation_approved": False,

        "shap_status": result["status"],

        "maximum_additivity_error": result["max_error"]
    }


# ==========================================================
# 15. BUILD COMPLIANCE MODEL EXPLANATION
# ==========================================================

def build_compliance_output(bundle, result):

    factors, positive, negative = build_factors(
        bundle,
        result,
        0
    )

    prediction = float(
        result["prediction"][0]
    )

    return {

        "status": "SUCCESS",

        "model": "Optimized LightGBM",

        "prediction_type": "next_week_compliance",

        "predicted_compliance": prediction,

        "predicted_compliance_percent": percentage(
            prediction
        ),

        "base_compliance": float(
            result["base_values"][0]
        ),

        "summary": (

            "Based on the available synthetic dietary "

            "history, the model estimates next week's "

            f"dietary consistency at {prediction * 100:.2f}%. "

            "This is a simulated estimate, not a guarantee."
        ),

        "positive_factors": positive,

        "negative_factors": negative,

        "all_factors": factors,

        "shap_status": result["status"],

        "maximum_additivity_error": result["max_error"]
    }


# ==========================================================
# 16. BUILD HEALTH MODEL EXPLANATION
# ==========================================================

def build_health_output(bundle, result):

    classes = resolve_health_classes(

        bundle["model"],

        bundle["metadata"]
    )

    prediction = result["prediction"]

    selected_index = int(
        np.argmax(prediction)
    )

    selected_class = classes[selected_index]

    class_explanations = {}

    for index, label in enumerate(classes):

        factors, positive, negative = build_factors(
            bundle,
            result,
            index
        )

        class_explanations[label] = {

            "probability": float(
                prediction[index]
            ),

            "probability_percent": percentage(
                prediction[index]
            ),

            "base_probability": float(
                result["base_values"][index]
            ),

            "positive_factors": positive,

            "negative_factors": negative,

            "all_factors": factors
        }

    selected = class_explanations[
        selected_class
    ]

    return {

        "status": "SUCCESS",

        "model": "Optimized XGBoost",

        "prediction_type": "next_quarter_health_trend",

        "predicted_health_trend": selected_class,

        "class_probabilities": {

            label: float(prediction[index])

            for index, label in enumerate(classes)
        },

        "summary": (

            "The synthetic-data model estimates a "

            f"'{selected_class}' health trend for the "

            "next quarter. This is not a medical "

            "assessment or a disease diagnosis."
        ),

        "positive_factors": selected[
            "positive_factors"
        ],

        "negative_factors": selected[
            "negative_factors"
        ],

        "all_factors": selected[
            "all_factors"
        ],

        "class_explanations": class_explanations,

        "shap_status": result["status"],

        "maximum_additivity_error": result["max_error"]
    }


# ==========================================================
# 17. PATIENT PROFILE EXTRACTION
# ==========================================================

def extract_patient_profile(bundles, patient_id):

    profile = {

        "user_id": patient_id,

        "is_synthetic": True,

        "data_source": "NutriRecIndia19M"
    }

    profile_fields = [

        "age",

        "age_group",

        "gender",

        "sex",

        "bmi",

        "bmi_category",

        "region",

        "state",

        "activity_level",

        "sleep_hours"
    ]

    conflicts = []

    for field in profile_fields:

        observed = []

        for bundle in bundles.values():

            frame = bundle["validation"]

            if field not in frame.columns:

                continue

            values = frame.loc[

                frame.user_id == patient_id,

                field
            ].dropna().unique()

            observed.extend([
                safe_value(value)
                for value in values
            ])

        unique = list(
            dict.fromkeys(observed)
        )

        if len(unique) == 1:

            profile[field] = unique[0]

        elif len(unique) > 1:

            conflicts.append(field)

    profile["unresolved_profile_fields"] = conflicts

    return profile


# ==========================================================
# 18. GENERATE PATIENT REPORT
# ==========================================================

def create_patient_report(bundles, patient_id):

    report = {

        "project": "NutriCare AI",

        "report_type": "synthetic_patient_demo",

        "patient": extract_patient_profile(
            bundles,
            patient_id
        ),

        "food_recommendation": {},

        "dietary_compliance": {},

        "health_trend": {},

        "safety": {

            "is_synthetic": True,

            "clinical_validation": False,

            "clinical_deployment_approved": False,

            "doctor_approval_status": "PENDING",

            "verified_nutrition_required": True,

            "allergy_verification_required": True,

            "disease_specific_review_required": True,

            "medication_review_required": True,

            "diet_plan_approved": False
        },

        "limitations": [

            "All model inputs come from synthetic validation data.",

            "Food ordering probability is not a measure of medical suitability.",

            "SHAP explains model behaviour, not medical causation.",

            "The model records may represent different observation dates.",

            "This report does not establish a synchronized patient timeline.",

            "Fresh independent holdout evaluation is pending.",

            "Clinical validation is pending.",

            "Not approved for clinical deployment."
        ]
    }

    output_keys = {

        "model1_food": "food_recommendation",

        "model2_compliance": "dietary_compliance",

        "model3_health": "health_trend"
    }

    errors = []

    for model_id, bundle in bundles.items():

        key = output_keys[model_id]

        print("\n" + "=" * 65)

        print("EXPLAINING:", model_id)

        try:

            record, observation_time = select_patient_record(
                bundle,
                patient_id
            )

            if record is None:

                report[key] = {

                    "status": "UNAVAILABLE",

                    "reason": (

                        "Required patient history "

                        "is unavailable."
                    )
                }

                print("Patient history: UNAVAILABLE")

                continue

            if not record.user_id.eq(patient_id).all():

                raise ValueError(
                    "Patient identity mismatch"
                )

            result = explain_patient(
                bundle,
                record
            )

            if model_id == "model1_food":

                output = build_food_output(
                    bundle,
                    record,
                    result
                )

            elif model_id == "model2_compliance":

                output = build_compliance_output(
                    bundle,
                    result
                )

            else:

                output = build_health_output(
                    bundle,
                    result
                )

            output["user_id"] = patient_id

            output["observation_time"] = observation_time

            output["missing_input_features"] = [

                feature

                for feature in bundle["features"]

                if result["input"][feature].isna().any()
            ]

            output["model_sha256"] = bundle[
                "original_hash"
            ]

            report[key] = output

            print("Patient identity: VERIFIED")

            print(
                "Observation time:",
                observation_time or "NOT AVAILABLE"
            )

            print("Prediction: SUCCESS")

            print("SHAP explanation: SUCCESS")

            print(
                "SHAP verification:",
                result["status"]
            )

            print(
                "Maximum additivity error:",
                result["max_error"]
            )

            print("Simple English explanation: SUCCESS")

        except Exception as error:

            report[key] = {

                "status": "FAILED",

                "reason": str(error)
            }

            errors.append({

                "model_id": model_id,

                "error": str(error)
            })

            print("ERROR:", error)

    return report, errors


# ==========================================================
# 19. GENERATE HUMAN READABLE REPORT
# ==========================================================

def generate_text_report(report):

    lines = [

        "NUTRICARE AI - PATIENT EXPLANATION REPORT",

        "=" * 65,

        "SYNTHETIC DEMONSTRATION ONLY",

        "",

        "Patient ID: " + report["patient"]["user_id"],

        ""
    ]

    sections = [

        ("FOOD PREFERENCE RANKING", "food_recommendation"),

        ("DIETARY COMPLIANCE", "dietary_compliance"),

        ("HEALTH TREND", "health_trend")
    ]

    for title, key in sections:

        result = report[key]

        lines.extend([

            title,

            "-" * 65,

            "Status: " + result["status"]
        ])

        if result["status"] != "SUCCESS":

            lines.extend([

                result.get("reason", "Unavailable"),

                ""
            ])

            continue

        if key == "food_recommendation":

            lines.append(

                "Food candidate: "

                + str(
                    result.get("food_name")
                    or "Name unavailable"
                )
            )

            lines.append(

                "Ordering probability: "

                + str(
                    result["ordering_probability_percent"]
                )

                + "%"
            )

        elif key == "dietary_compliance":

            lines.append(

                "Estimated dietary consistency: "

                + str(
                    result["predicted_compliance_percent"]
                )

                + "%"
            )

        else:

            lines.append(

                "Simulated health trend: "

                + result["predicted_health_trend"]
            )

        lines.extend([

            "",

            result["summary"],

            "",

            "FACTORS INCREASING THE MODEL ESTIMATE"
        ])

        for factor in result["positive_factors"]:

            lines.append(
                "- " + factor["explanation"]
            )

        lines.extend([

            "",

            "FACTORS DECREASING THE MODEL ESTIMATE"
        ])

        for factor in result["negative_factors"]:

            lines.append(
                "- " + factor["explanation"]
            )

        lines.extend([

            "",

            "SHAP verification: " + result["shap_status"],

            ""
        ])

    lines.extend([

        "SAFETY AND LIMITATIONS",

        "-" * 65,

        "Doctor approval: PENDING",

        "Clinical validation: PENDING",

        "Clinical deployment: NOT APPROVED",

        ""
    ])

    for limitation in report["limitations"]:

        lines.append("- " + limitation)

    return "\n".join(lines)


# ==========================================================
# 20. MAIN FUNCTION
# ==========================================================

def main():

    parser = argparse.ArgumentParser(

        description="NutriCare AI synthetic patient explanation"
    )

    parser.add_argument(

        "--user-id",

        default=None,

        help="Optional synthetic validation user ID"
    )

    args = parser.parse_args()

    print("=" * 65)

    print(
        "NUTRICARE AI - PATIENT EXPLANATION ENGINE"
    )

    print("=" * 65)

    bundles = {}

    for model_id in CONFIG:

        print("\nLOADING:", model_id)

        bundles[model_id] = load_model_bundle(
            model_id
        )

    patient_id = select_patient(

        bundles,

        args.user_id
    )

    print("\nSELECTED PATIENT")

    print("Patient ID:", patient_id)

    print("Dataset type: SYNTHETIC")

    report, errors = create_patient_report(

        bundles,

        patient_id
    )

    # Verify that all model files remain unchanged.

    unchanged = True

    for bundle in bundles.values():

        if file_hash(
            bundle["model_path"]
        ) != bundle["original_hash"]:

            unchanged = False

            errors.append({

                "model_id": bundle["id"],

                "error": "Model file changed"
            })

    report["model_integrity_verified"] = unchanged

    sections = [

        "food_recommendation",

        "dietary_compliance",

        "health_trend"
    ]

    successful = sum(

        report[key]["status"] == "SUCCESS"

        for key in sections
    )

    unavailable = sum(

        report[key]["status"] == "UNAVAILABLE"

        for key in sections
    )

    identity_verified = all(

        report[key].get("user_id") == patient_id

        for key in sections

        if report[key]["status"] == "SUCCESS"
    ) and successful > 0

    complete = (

        successful == 3

        and unchanged

        and identity_verified

        and not errors
    )

    report["engine_status"] = (

        "SUCCESS"

        if complete

        else "PARTIAL_OR_FAILED"
    )

    report["same_patient_identity_verified"] = (
        identity_verified
    )

    report["errors"] = errors

    safe_id = re.sub(

        r"[^A-Za-z0-9_-]",

        "_",

        patient_id
    )

    patient_folder = OUT / safe_id

    patient_folder.mkdir(

        parents=True,

        exist_ok=True
    )

    json_path = (

        patient_folder

        / "patient_explanation.json"
    )

    text_path = (

        patient_folder

        / "patient_explanation.txt"
    )

    save_json(
        json_path,
        report
    )

    text_path.write_text(

        generate_text_report(report),

        encoding="utf-8"
    )

    summary = {

        "patient_id": patient_id,

        "total_models": len(bundles),

        "models_successfully_explained": successful,

        "models_unavailable": unavailable,

        "explanation_errors": len(errors),

        "same_patient_identity_verified": identity_verified,

        "synchronized_observation_time_verified": False,

        "model_files_unchanged": unchanged,

        "simple_english_explanations": successful > 0,

        "model_retraining": False,

        "test_data_used": False,

        "fresh_independent_holdout": False,

        "clinical_validation": False,

        "clinical_deployment_approved": False,

        "doctor_approval_status": "PENDING",

        "nutrition_verified": False,

        "engine_status": report["engine_status"],

        "json_report": str(json_path),

        "text_report": str(text_path),

        "errors": errors
    }

    save_json(

        patient_folder / "patient_engine_summary.json",

        summary
    )

    print("\n" + "=" * 65)

    print("FINAL PATIENT EXPLANATION ENGINE SUMMARY")

    print("=" * 65)

    print("Patient ID:", patient_id)

    print("Total models:", len(bundles))

    print(
        "Models successfully explained:",
        successful
    )

    print("Models unavailable:", unavailable)

    print("Explanation errors:", len(errors))

    print(

        "Same patient identity verification:",

        "SUCCESS" if identity_verified else "FAILED"
    )

    print(
        "Synchronized observation time: NOT VERIFIED"
    )

    print(

        "Model files unchanged:",

        "YES" if unchanged else "NO"
    )

    print(

        "Simple English explanations:",

        "SUCCESS" if successful > 0 else "FAILED"
    )

    print("Model retraining: NO")

    print("Test data used: NO")

    print("Fresh independent holdout: PENDING")

    print("Nutrition verification: PENDING")

    print("Doctor approval: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print("JSON report:", json_path)

    print("Text report:", text_path)

    print("Reports saved:", patient_folder)

    print("\n" + "=" * 65)

    if complete:

        print(
            "PATIENT EXPLANATION ENGINE COMPLETED"
        )

    else:

        print(
            "PATIENT EXPLANATION ENGINE INCOMPLETE"
        )

        print(
            "Review the saved summary and errors."
        )

        raise SystemExit(1)

    print("=" * 65)


# ==========================================================
# 21. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":

    main()
