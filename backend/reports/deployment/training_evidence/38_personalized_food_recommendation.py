
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

import joblib
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


# ==========================================================
# NUTRICARE AI
# STEP 38 - PERSONALIZED FOOD RECOMMENDATION ENGINE
# CORRECTED VERSION - MODEL DATATYPE ALIGNMENT
# ==========================================================


# ==========================================================
# 1. PROJECT CONFIGURATION
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

MODEL_DIR = (
    BASE / "models" / "optimized" / "model1_food"
)

MODEL_FILE = (
    MODEL_DIR / "food_recommendation_model.joblib"
)

METADATA_FILE = (
    MODEL_DIR / "model_metadata.json"
)

PROFILE_FILE = (
    BASE / "data" / "patient_profiles"
    / "demo_patient_profile.json"
)

SAFETY_FILE = (
    BASE / "reports" / "food_safety"
    / "food_safety_summary.json"
)

ELIGIBLE_FILE = (
    BASE / "data" / "recommendations"
    / "eligible_foods.csv"
)

TRAIN_FILE = (
    BASE / "data" / "splits"
    / "model1_food" / "train.csv"
)

VALIDATION_FILE = (
    BASE / "data" / "splits"
    / "model1_food" / "validation.csv"
)

OUTPUT_DIR = (
    BASE / "data" / "recommendations"
)

REPORT_DIR = (
    BASE / "reports" / "recommendation"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

TOP_K = 10
EXPECTED_FEATURE_COUNT = 28

CLINICAL_RELEASE_ENABLED = False


# ==========================================================
# 2. HELPER FUNCTIONS
# ==========================================================

def file_hash(path):

    sha = hashlib.sha256()

    with path.open("rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            sha.update(block)

    return sha.hexdigest()


def read_json(path):

    if not path.is_file():

        raise FileNotFoundError(
            f"JSON file missing: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig"
    ) as file:

        return json.load(file)


def save_json(data, path):

    temp = path.with_suffix(".tmp")

    temp.write_text(

        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        ),

        encoding="utf-8"
    )

    temp.replace(path)


def save_csv(dataframe, path):

    temp = path.with_suffix(".tmp")

    dataframe.to_csv(
        temp,
        index=False,
        encoding="utf-8-sig"
    )

    temp.replace(path)


def normalize(value):

    return (
        str(value)
        .strip()
        .lower()
        .replace(" ", "_")
    )


def true_mask(series):

    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "1.0", "yes"])
    )


# ==========================================================
# 3. REQUIRED FILE VERIFICATION
# ==========================================================

def verify_files():

    required = [

        MODEL_FILE,
        METADATA_FILE,
        PROFILE_FILE,
        SAFETY_FILE,
        ELIGIBLE_FILE,
        TRAIN_FILE,
        VALIDATION_FILE
    ]

    missing = [

        str(path)

        for path in required

        if not path.is_file()
    ]

    if missing:

        raise FileNotFoundError(
            "Missing required files:\n"
            + "\n".join(missing)
        )

    print("\nREQUIRED FILE VERIFICATION")

    for path in required:

        print(f"{path.name}: SUCCESS")

    return required


# ==========================================================
# 4. LOAD OPTIMIZED MODEL
# ==========================================================

def load_model():

    artifact = joblib.load(MODEL_FILE)

    if isinstance(artifact, dict):

        model = None

        for key in [
            "pipeline",
            "model",
            "estimator"
        ]:

            candidate = artifact.get(key)

            if hasattr(candidate, "predict_proba"):

                model = candidate
                break

        if model is None:

            raise ValueError(
                "No classifier found in model artifact"
            )

    else:

        model = artifact

    if not hasattr(model, "predict_proba"):

        raise TypeError(
            "Model does not support predict_proba"
        )

    return model


# ==========================================================
# 5. EXACT MODEL FEATURE ALIGNMENT
# ==========================================================

def get_feature_names(model, metadata):

    if hasattr(model, "feature_names_in_"):

        features = list(
            model.feature_names_in_
        )

    else:

        features = None

        for key in [

            "feature_columns",
            "input_features",
            "feature_names",
            "features"
        ]:

            value = metadata.get(key)

            if (
                isinstance(value, list)
                and value
                and all(
                    isinstance(item, str)
                    for item in value
                )
            ):

                features = value
                break

    if not features:

        raise ValueError(
            "Exact trained feature names unavailable"
        )

    features = [
        str(feature)
        for feature in features
    ]

    if len(features) != len(set(features)):

        raise ValueError(
            "Duplicate model input features"
        )

    if len(features) != EXPECTED_FEATURE_COUNT:

        raise ValueError(

            f"Expected {EXPECTED_FEATURE_COUNT} "
            f"features, found {len(features)}"
        )

    forbidden = {

        "ordered",
        "action",
        "target",
        "final_order",
        "final_order_flag",
        "is_ordered",
        "user_id",
        "patient_id",
        "is_synthetic",
        "data_source"
    }

    invalid = [

        feature

        for feature in features

        if normalize(feature) in forbidden
    ]

    if invalid:

        raise ValueError(
            f"Forbidden model inputs: {invalid}"
        )

    return features


# ==========================================================
# 6. FITTED PREPROCESSOR INSPECTION
# ==========================================================

def find_column_transformer(transformer):

    if isinstance(
        transformer,
        ColumnTransformer
    ):

        return transformer

    if isinstance(transformer, Pipeline):

        for _, step in transformer.steps:

            result = find_column_transformer(step)

            if result is not None:

                return result

    return None


def find_encoder(transformer):

    if isinstance(transformer, OneHotEncoder):

        return transformer

    if isinstance(transformer, Pipeline):

        for _, step in transformer.steps:

            result = find_encoder(step)

            if result is not None:

                return result

    return None


def resolve_columns(columns, input_names):

    if isinstance(columns, str):

        return [columns]

    if isinstance(columns, slice):

        return list(input_names[columns])

    if isinstance(columns, (int, np.integer)):

        return [input_names[int(columns)]]

    columns = list(columns)

    if not columns:

        return []

    if all(
        isinstance(c, (bool, np.bool_))
        for c in columns
    ):

        return [

            name

            for name, selected in zip(
                input_names,
                columns
            )

            if selected
        ]

    if all(
        isinstance(c, (int, np.integer))
        for c in columns
    ):

        return [

            input_names[int(c)]

            for c in columns
        ]

    return [str(c) for c in columns]


# ==========================================================
# 7. SAFE DATATYPE CONVERSION
# ==========================================================

def convert_numeric(series, column):

    converted = pd.to_numeric(
        series,
        errors="coerce"
    )

    invalid = (
        series.notna()
        & converted.isna()
    )

    if invalid.any():

        examples = (

            series.loc[invalid]
            .astype(str)
            .unique()[:5]
            .tolist()
        )

        raise ValueError(

            f"Invalid numeric values in "
            f"{column}: {examples}"
        )

    result = converted.astype("float64")

    if np.isinf(result.to_numpy()).any():

        raise ValueError(
            f"Infinite numeric values in {column}"
        )

    return result


def convert_boolean(series, column):

    mapping = {

        "true": True,
        "false": False,
        "1": True,
        "0": False,
        "1.0": True,
        "0.0": False
    }

    converted = (

        series.astype(str)
        .str.strip()
        .str.lower()
        .map(mapping)
    )

    invalid = (
        series.notna()
        & converted.isna()
    )

    if invalid.any():

        raise ValueError(

            f"Invalid boolean values in "
            f"{column}: "

            f"{series.loc[invalid].unique()[:5]}"
        )

    return (

        converted.astype(object)
        .where(
            converted.notna(),
            np.nan
        )
    )


def convert_string(series):

    return (

        series.map(

            lambda value:

            str(value)
            if pd.notna(value)
            else np.nan
        )

        .astype(object)
    )


def get_category_type(categories):

    categories = np.asarray(categories)

    if categories.dtype.kind == "b":

        return "boolean"

    if categories.dtype.kind in "iuf":

        return "numeric"

    valid = [

        value

        for value in categories

        if not pd.isna(value)
    ]

    if not valid:

        raise ValueError(
            "Encoder category datatype unavailable"
        )

    if all(

        isinstance(value, (bool, np.bool_))

        for value in valid
    ):

        return "boolean"

    if all(

        isinstance(
            value,
            (
                int,
                float,
                np.integer,
                np.floating
            )
        )

        for value in valid
    ):

        return "numeric"

    if all(

        isinstance(value, (str, np.str_))

        for value in valid
    ):

        return "string"

    raise ValueError(

        f"Unsupported encoder categories: "
        f"{valid[:5]}"
    )


# ==========================================================
# 8. AUTOMATIC MODEL INPUT DATATYPE ALIGNMENT
# ==========================================================

def align_model_input_types(model, X):

    X = X.copy()

    preprocessor = find_column_transformer(model)

    if preprocessor is None:

        raise ValueError(
            "Fitted ColumnTransformer not found"
        )

    input_names = list(

        getattr(

            preprocessor,

            "feature_names_in_",

            X.columns
        )
    )

    alignment_records = []

    categorical_count = 0
    numeric_count = 0

    processed_columns = set()

    for name, transformer, columns in (
        preprocessor.transformers_
    ):

        if isinstance(transformer, str):

            if transformer == "drop":

                continue

            if transformer == "passthrough":

                raise ValueError(
                    "Unsupported passthrough branch. "
                    "Inspect original training schema."
                )

        selected = resolve_columns(
            columns,
            input_names
        )

        if not selected:

            continue

        encoder = find_encoder(transformer)

        # --------------------------------------------------
        # CATEGORICAL FEATURES
        # --------------------------------------------------

        if encoder is not None:

            if not hasattr(
                encoder,
                "categories_"
            ):

                raise ValueError(
                    "Categorical encoder is not fitted"
                )

            if len(selected) != len(
                encoder.categories_
            ):

                raise ValueError(
                    f"Encoder feature count mismatch: {name}"
                )

            for column, categories in zip(

                selected,

                encoder.categories_
            ):

                if column not in X.columns:

                    raise ValueError(
                        f"Missing feature: {column}"
                    )

                if column in processed_columns:

                    raise ValueError(
                        f"Repeated feature branch: {column}"
                    )

                original_dtype = str(
                    X[column].dtype
                )

                missing_before = int(
                    X[column].isna().sum()
                )

                expected_type = get_category_type(
                    categories
                )

                if expected_type == "numeric":

                    X[column] = convert_numeric(
                        X[column],
                        column
                    )

                elif expected_type == "boolean":

                    X[column] = convert_boolean(
                        X[column],
                        column
                    )

                elif expected_type == "string":

                    X[column] = convert_string(
                        X[column]
                    )

                missing_after = int(
                    X[column].isna().sum()
                )

                if missing_before != missing_after:

                    raise ValueError(
                        f"Missing value count changed: {column}"
                    )

                alignment_records.append({

                    "feature": column,

                    "feature_group": "categorical",

                    "original_dtype": original_dtype,

                    "expected_type": expected_type,

                    "aligned_dtype": str(
                        X[column].dtype
                    ),

                    "missing_before": missing_before,

                    "missing_after": missing_after
                })

                categorical_count += 1

                processed_columns.add(column)

        # --------------------------------------------------
        # NUMERIC FEATURES
        # --------------------------------------------------

        else:

            for column in selected:

                if column not in X.columns:

                    raise ValueError(
                        f"Missing feature: {column}"
                    )

                if column in processed_columns:

                    raise ValueError(
                        f"Repeated feature branch: {column}"
                    )

                original_dtype = str(
                    X[column].dtype
                )

                missing_before = int(
                    X[column].isna().sum()
                )

                X[column] = convert_numeric(
                    X[column],
                    column
                )

                missing_after = int(
                    X[column].isna().sum()
                )

                if missing_before != missing_after:

                    raise ValueError(
                        f"Missing value count changed: {column}"
                    )

                alignment_records.append({

                    "feature": column,

                    "feature_group": "numeric",

                    "original_dtype": original_dtype,

                    "expected_type": "numeric",

                    "aligned_dtype": str(
                        X[column].dtype
                    ),

                    "missing_before": missing_before,

                    "missing_after": missing_after
                })

                numeric_count += 1

                processed_columns.add(column)

    unresolved = (

        set(X.columns)

        - processed_columns
    )

    if unresolved:

        raise ValueError(

            "Unresolved feature datatypes: "

            f"{sorted(unresolved)}"
        )

    if categorical_count != 11 or numeric_count != 17:

        raise ValueError(
            "Unexpected feature groups. "
            f"Numeric={numeric_count}, "
            f"Categorical={categorical_count}. "
            "Expected 17 numeric and 11 categorical."
        )

    alignment_report = pd.DataFrame(
        alignment_records
    )

    print("\nMODEL DATATYPE ALIGNMENT")

    print(

        alignment_report[

            [
                "feature",
                "original_dtype",
                "expected_type",
                "aligned_dtype"
            ]

        ].to_string(index=False)
    )

    print("\nNumeric features:", numeric_count)

    print(
        "Categorical features:",
        categorical_count
    )

    print(
        "Total aligned features:",
        len(processed_columns)
    )

    print("Datatype alignment: SUCCESS")

    save_csv(

        alignment_report,

        REPORT_DIR /
        "model_input_datatype_alignment.csv"
    )

    return X


# ==========================================================
# 9. PATIENT SAFETY GATE
# ==========================================================

def verify_patient_gate(
    profile,
    safety_report,
    eligible
):

    if profile.get("is_demo") is not True:

        raise ValueError(
            "Only demo profiles are supported"
        )

    patient_id = profile.get("patient_id")

    if not patient_id:

        raise ValueError(
            "Patient ID unavailable"
        )

    if safety_report.get(
        "patient_id"
    ) != patient_id:

        raise ValueError(
            "Patient and safety report mismatch"
        )

    if safety_report.get(
        "filtering_engine_status"
    ) != "SUCCESS":

        raise ValueError(
            "Food safety filtering incomplete"
        )

    reported_count = safety_report.get(
        "eligible_food_candidate_rows"
    )

    if reported_count != len(eligible):

        raise ValueError(
            "Eligible food count mismatch"
        )

    if not eligible.empty:

        raise ValueError(

            "Unexpected eligible foods while "
            "clinical release is disabled"
        )

    reasons = list(

        profile.get("safety", {}).get(

            "blocking_reasons",

            []
        )
    )

    reasons.extend([

        "NUTRITION_VERIFICATION_PENDING",

        "ALLERGEN_VERIFICATION_PENDING",

        "DOCTOR_APPROVAL_PENDING",

        "PATIENT_ML_FEATURE_ALIGNMENT_PENDING",

        "FRESH_INDEPENDENT_HOLDOUT_PENDING",

        "CLINICAL_VALIDATION_PENDING",

        "CLINICAL_RELEASE_DISABLED"
    ])

    return list(
        dict.fromkeys(reasons)
    )


# ==========================================================
# 10. LOAD RESEARCH VALIDATION DATA
# ==========================================================

def load_research_data(features):

    validation = pd.read_csv(

        VALIDATION_FILE,

        low_memory=False,

        dtype={"user_id": str}
    )

    if validation.empty:

        raise ValueError(
            "Validation dataset is empty"
        )

    required = [

        "user_id",

        "is_synthetic",

        *features
    ]

    missing = [

        column

        for column in required

        if column not in validation.columns
    ]

    if missing:

        raise ValueError(
            f"Missing validation columns: {missing}"
        )

    if validation["user_id"].isna().any():

        raise ValueError(
            "Missing validation user IDs"
        )

    train = pd.read_csv(

        TRAIN_FILE,

        usecols=["user_id"],

        dtype={"user_id": str}
    )

    train_users = set(
        train["user_id"].dropna()
    )

    validation_users = set(
        validation["user_id"]
    )

    overlap = (
        train_users & validation_users
    )

    if overlap:

        raise ValueError(
            f"Train-validation user overlap: "
            f"{len(overlap)}"
        )

    research = validation.loc[

        true_mask(
            validation["is_synthetic"]
        )

    ].copy()

    if research.empty:

        raise ValueError(
            "No synthetic validation records"
        )

    return research, len(overlap)


# ==========================================================
# 11. SELECT SYNTHETIC RESEARCH USER
# ==========================================================

def select_research_user(dataframe):

    dish_column = None

    for column in [

        "dish_name",

        "food_name",

        "dish_shown",

        "recommended_dish",

        "dish"
    ]:

        if column in dataframe.columns:

            dish_column = column
            break

    if dish_column is None:

        raise ValueError(
            "Food name column not identified"
        )

    usable = dataframe.loc[

        dataframe[dish_column].notna()

        & dataframe[dish_column]
        .astype(str)
        .str.strip()
        .ne("")

    ].copy()

    if usable.empty:

        raise ValueError(
            "No usable food names"
        )

    usable["user_id"] = (
        usable["user_id"].astype(str)
    )

    coverage = (

        usable.groupby("user_id")[
            dish_column
        ]

        .nunique()

        .sort_values(ascending=False)
    )

    candidates = coverage[
        coverage >= TOP_K
    ]

    if candidates.empty:

        user_id = str(
            coverage.index[0]
        )

    else:

        user_id = sorted(
            candidates.index
        )[0]

    user_rows = usable.loc[

        usable["user_id"] == user_id

    ].copy()

    return user_id, user_rows, dish_column


# ==========================================================
# 12. PREDICT FOOD ORDERING PROBABILITY
# ==========================================================

def predict_probabilities(
    model,
    dataframe,
    features
):

    missing = [

        feature

        for feature in features

        if feature not in dataframe.columns
    ]

    if missing:

        raise ValueError(
            f"Missing prediction features: {missing}"
        )

    X = dataframe.loc[
        :, features
    ].copy()

    if X.empty:

        raise ValueError(
            "Prediction dataset is empty"
        )

    if list(X.columns) != features:

        raise ValueError(
            "Feature order mismatch"
        )

    print("\nPREDICTION INPUT INFORMATION")

    print("Prediction rows:", len(X))

    print(
        "Input features:",
        len(X.columns)
    )

    # ------------------------------------------------------
    # IMPORTANT DATATYPE MISMATCH FIX
    # ------------------------------------------------------

    X = align_model_input_types(
        model,
        X
    )

    if list(X.columns) != features:

        raise ValueError(
            "Feature order changed during alignment"
        )

    classes = list(model.classes_)

    positive_indices = [

        index

        for index, label in enumerate(classes)

        if str(label).strip() in {

            "1",

            "1.0",

            "True",

            "true"
        }
    ]

    if len(positive_indices) != 1:

        raise ValueError(

            f"Positive ordering class unclear: "
            f"{classes}"
        )

    positive_index = positive_indices[0]

    print("\nModel classes:", classes)

    print(
        "Positive class index:",
        positive_index
    )

    # ------------------------------------------------------
    # SAMPLE PREDICTION VERIFICATION
    # ------------------------------------------------------

    sample_size = min(5, len(X))

    sample_probabilities = np.asarray(

        model.predict_proba(
            X.head(sample_size)
        ),

        dtype=np.float64
    )

    if not np.isfinite(
        sample_probabilities
    ).all():

        raise ValueError(
            "Invalid sample predictions"
        )

    print("Sample prediction: SUCCESS")

    # ------------------------------------------------------
    # COMPLETE MODEL PREDICTION
    # ------------------------------------------------------

    probabilities = np.asarray(

        model.predict_proba(X),

        dtype=np.float64
    )

    expected_shape = (
        len(X),
        len(classes)
    )

    if probabilities.shape != expected_shape:

        raise ValueError(

            f"Unexpected probability shape: "
            f"{probabilities.shape}"
        )

    if not np.isfinite(
        probabilities
    ).all():

        raise ValueError(
            "Non-finite model probabilities"
        )

    if (

        (probabilities < 0).any()

        or (probabilities > 1).any()
    ):

        raise ValueError(
            "Probability outside [0, 1]"
        )

    if not np.allclose(

        probabilities.sum(axis=1),

        1.0,

        atol=1e-6
    ):

        raise ValueError(
            "Probability normalization failed"
        )

    scores = probabilities[
        :, positive_index
    ]

    print("\nPREDICTION VERIFICATION")

    print("Prediction status: SUCCESS")

    print("Total predictions:", len(scores))

    print(
        "Minimum probability:",
        float(scores.min())
    )

    print(
        "Maximum probability:",
        float(scores.max())
    )

    print(
        "Mean probability:",
        float(scores.mean())
    )

    print(
        "Probability range verification: SUCCESS"
    )

    return scores


# ==========================================================
# 13. GENERATE RESEARCH FOOD RANKING
# ==========================================================

def generate_research_ranking(

    model,

    user_rows,

    features,

    dish_column,

    user_id
):

    scores = predict_probabilities(

        model,

        user_rows,

        features
    )

    scored = pd.DataFrame({

        "research_user_id": user_id,

        "dish_name": (

            user_rows[dish_column]

            .astype(str)

            .str.strip()

            .to_numpy()
        ),

        "ordering_probability": scores
    })

    scored["normalized_dish_name"] = (

        scored["dish_name"]

        .str.lower()

        .str.replace(
            r"\s+",
            " ",
            regex=True
        )
    )

    ranking = (

        scored.groupby(

            "normalized_dish_name",

            as_index=False
        )

        .agg(

            dish_name=(
                "dish_name",
                "first"
            ),

            mean_ordering_probability=(

                "ordering_probability",

                "mean"
            ),

            scored_interactions=(

                "ordering_probability",

                "size"
            )
        )

        .sort_values(

            [

                "mean_ordering_probability",

                "normalized_dish_name"
            ],

            ascending=[False, True]
        )

        .head(TOP_K)

        .reset_index(drop=True)
    )

    ranking.insert(

        0,

        "rank",

        range(1, len(ranking) + 1)
    )

    ranking.insert(

        1,

        "research_user_id",

        user_id
    )

    ranking["ordering_score_percent"] = (

        ranking["mean_ordering_probability"]

        * 100

    ).round(4)

    ranking["model"] = "optimized_lightgbm"

    ranking["is_synthetic"] = True

    ranking["nutrition_suitability_verified"] = False

    ranking["allergen_safety_verified"] = False

    ranking["clinical_use_allowed"] = False

    ranking["recommendation_type"] = (
        "RESEARCH_ONLY"
    )

    ranking["explanation"] = (

        "Ranked using mean predicted ordering "
        "probability across synthetic historical "
        "interactions. This is not a nutrition "
        "suitability or medical safety score."
    )

    return ranking


# ==========================================================
# 14. PATIENT RECOMMENDATION RESPONSE
# ==========================================================

def create_patient_response(
    profile,
    blockers
):

    return {

        "project": "NutriCare AI",

        "patient_id": profile["patient_id"],

        "is_demo": True,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "recommendation_status":
            "BLOCKED_PENDING_VERIFICATION",

        "patient_ml_prediction_performed":
            False,

        "clinical_recommendations": [],

        "recommendation_count": 0,

        "blocking_reasons": blockers,

        "nutrition_verified": False,

        "allergen_verified": False,

        "doctor_approved": False,

        "clinical_use_allowed": False,

        "message": (

            "Personalized diet recommendations "
            "are unavailable until nutrition, "
            "allergen, patient feature alignment "
            "and clinical review requirements "
            "are completed."
        )
    }


# ==========================================================
# 15. VALIDATION TESTS
# ==========================================================

def run_tests(

    ranking,

    response,

    features,

    overlap,

    eligible
):

    tests = []

    def record(name, passed):

        tests.append({

            "test": name,

            "status": (

                "PASS"

                if bool(passed)

                else "FAIL"
            )
        })

    record(

        "Exact model feature count",

        len(features)
        == EXPECTED_FEATURE_COUNT
    )

    record(

        "Unique model features",

        len(features)
        == len(set(features))
    )

    record(

        "Train-validation user isolation",

        overlap == 0
    )

    record(

        "Research ranking generated",

        not ranking.empty
    )

    record(

        "Top K limit",

        len(ranking) <= TOP_K
    )

    record(

        "Unique ranked dish names",

        not ranking[
            "normalized_dish_name"
        ].duplicated().any()
    )

    record(

        "Descending ranking order",

        ranking[
            "mean_ordering_probability"
        ].is_monotonic_decreasing
    )

    record(

        "Valid ordering probabilities",

        ranking[
            "mean_ordering_probability"
        ].between(0, 1).all()
    )

    record(

        "Single research user",

        ranking[
            "research_user_id"
        ].nunique() == 1
    )

    record(

        "Synthetic research records only",

        ranking["is_synthetic"].all()
    )

    record(

        "Research clinical use prevented",

        not ranking[
            "clinical_use_allowed"
        ].any()
    )

    record(

        "No unapproved eligible foods",

        eligible.empty
    )

    record(

        "Patient recommendation blocked",

        response["recommendation_count"] == 0
    )

    record(

        "No fabricated patient prediction",

        response[
            "patient_ml_prediction_performed"
        ] is False
    )

    record(

        "Clinical release disabled",

        CLINICAL_RELEASE_ENABLED is False
    )

    return tests


# ==========================================================
# 16. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 70)

    print(

        "NUTRICARE AI - PERSONALIZED "
        "FOOD RECOMMENDATION"
    )

    print("=" * 70)

    # ------------------------------------------------------
    # VERIFY REQUIRED FILES
    # ------------------------------------------------------

    required_files = verify_files()

    model_files = sorted(

        (BASE / "models").rglob(
            "*.joblib"
        )
    )

    protected_files = set(

        required_files + model_files
    )

    original_hashes = {

        path: file_hash(path)

        for path in protected_files
    }

    # ------------------------------------------------------
    # LOAD OPTIMIZED MODEL
    # ------------------------------------------------------

    model = load_model()

    metadata = read_json(
        METADATA_FILE
    )

    features = get_feature_names(

        model,

        metadata
    )

    print("\nMODEL INFORMATION")

    print("Model loading: SUCCESS")

    print(

        "Model type:",

        type(model).__name__
    )

    print(

        "Input features:",

        len(features)
    )

    print("\nTRAINED INPUT FEATURES")

    for index, feature in enumerate(

        features,

        start=1
    ):

        print(f"{index}. {feature}")

    # ------------------------------------------------------
    # VERIFY PATIENT SAFETY
    # ------------------------------------------------------

    profile = read_json(
        PROFILE_FILE
    )

    safety_report = read_json(
        SAFETY_FILE
    )

    eligible = pd.read_csv(

        ELIGIBLE_FILE,

        low_memory=False
    )

    blockers = verify_patient_gate(

        profile,

        safety_report,

        eligible
    )

    print("\nPATIENT SAFETY INFORMATION")

    print(

        "Patient ID:",

        profile["patient_id"]
    )

    print(

        "Eligible food records:",

        len(eligible)
    )

    print(
        "Patient recommendation: BLOCKED"
    )

    # ------------------------------------------------------
    # LOAD RESEARCH DATA
    # ------------------------------------------------------

    research, overlap = (

        load_research_data(features)
    )

    user_id, user_rows, dish_column = (

        select_research_user(research)
    )

    print("\nRESEARCH DATA INFORMATION")

    print(

        "Synthetic validation rows:",

        len(research)
    )

    print(

        "Research user ID:",

        user_id
    )

    print(

        "Research user interactions:",

        len(user_rows)
    )

    print(

        "Food name column:",

        dish_column
    )

    print(

        "Train-validation user overlap:",

        overlap
    )

    print("Test data used: NO")

    # ------------------------------------------------------
    # GENERATE FOOD RANKING
    # ------------------------------------------------------

    print(
        "\nGENERATING RESEARCH FOOD RANKING..."
    )

    ranking = generate_research_ranking(

        model,

        user_rows,

        features,

        dish_column,

        user_id
    )

    response = create_patient_response(

        profile,

        blockers
    )

    # ------------------------------------------------------
    # VALIDATION TESTS
    # ------------------------------------------------------

    tests = run_tests(

        ranking,

        response,

        features,

        overlap,

        eligible
    )

    passed = sum(

        test["status"] == "PASS"

        for test in tests
    )

    failed = len(tests) - passed

    print("\nVALIDATION TESTS")

    for test in tests:

        print(

            test["test"],

            ":",

            test["status"]
        )

    save_json(

        tests,

        REPORT_DIR /
        "recommendation_validation_tests.json"
    )

    if failed:

        raise ValueError(
            "Recommendation validation failed"
        )

    # ------------------------------------------------------
    # ORIGINAL FILE INTEGRITY VERIFICATION
    # ------------------------------------------------------

    unchanged = all(

        path.is_file()

        and file_hash(path) == old_hash

        for path, old_hash
        in original_hashes.items()
    )

    if not unchanged:

        raise ValueError(
            "Original file integrity check failed"
        )

    # ------------------------------------------------------
    # OUTPUT FILES
    # ------------------------------------------------------

    ranking_file = (

        OUTPUT_DIR /
        "research_food_ranking.csv"
    )

    response_file = (

        OUTPUT_DIR /
        "patient_recommendation_response.json"
    )

    clinical_file = (

        OUTPUT_DIR /
        "clinical_food_recommendations.csv"
    )

    save_csv(

        ranking,

        ranking_file
    )

    save_json(

        response,

        response_file
    )

    empty_clinical = pd.DataFrame(

        columns=[

            "patient_id",

            "dish_id",

            "dish_name",

            "doctor_approved",

            "clinical_use_allowed"
        ]
    )

    save_csv(

        empty_clinical,

        clinical_file
    )

    # ------------------------------------------------------
    # DISPLAY RESEARCH RANKING
    # ------------------------------------------------------

    print(
        "\nTOP RESEARCH FOOD CANDIDATES"
    )

    print(
        "RESEARCH ONLY - NOT A PATIENT DIET PLAN"
    )

    display_columns = [

        "rank",

        "dish_name",

        "ordering_score_percent",

        "scored_interactions"
    ]

    print(

        ranking[display_columns]

        .to_string(index=False)
    )

    # ------------------------------------------------------
    # FINAL SUMMARY
    # ------------------------------------------------------

    summary = {

        "project": "NutriCare AI",

        "step": 38,

        "model": "optimized_lightgbm",

        "model_loading": "SUCCESS",

        "model_input_features":
            len(features),

        "numeric_features": 17,

        "categorical_features": 11,

        "model_datatype_alignment":
            "SUCCESS",

        "research_feature_alignment":
            "SUCCESS",

        "patient_feature_alignment":
            "PENDING",

        "patient_id":
            profile["patient_id"],

        "research_user_id":
            user_id,

        "synthetic_research_rows":
            len(user_rows),

        "train_validation_user_overlap":
            overlap,

        "research_food_ranking":
            "SUCCESS",

        "research_ranked_foods":
            len(ranking),

        "clinical_eligible_foods":
            len(eligible),

        "clinical_recommendations":
            0,

        "patient_ml_prediction_performed":
            False,

        "shap_explanation_generated":
            False,

        "validation_tests":
            len(tests),

        "validation_tests_passed":
            passed,

        "validation_tests_failed":
            failed,

        "model_files_checked":
            len(model_files),

        "original_input_files_unchanged":
            unchanged,

        "model_files_unchanged":
            unchanged,

        "model_retraining":
            False,

        "hyperparameter_tuning":
            False,

        "test_data_used":
            False,

        "nutrition_verification":
            "PENDING",

        "allergen_verification":
            "PENDING",

        "doctor_approval":
            "PENDING",

        "fresh_independent_holdout":
            "PENDING",

        "clinical_validation":
            "PENDING",

        "clinical_deployment":
            "NOT APPROVED",

        "patient_recommendation_status":
            "BLOCKED_PENDING_VERIFICATION",

        "engine_status":
            "SUCCESS"
    }

    save_json(

        summary,

        REPORT_DIR /
        "food_recommendation_summary.json"
    )

    print("\n" + "=" * 70)

    print(

        "FINAL PERSONALIZED FOOD "
        "RECOMMENDATION SUMMARY"
    )

    print("=" * 70)

    for key, value in summary.items():

        label = key.replace(

            "_",

            " "
        ).capitalize()

        print(
            f"{label}: {value}"
        )

    print(

        "\nResearch ranking:",

        ranking_file
    )

    print(

        "Patient response:",

        response_file
    )

    print(

        "Clinical recommendations:",

        clinical_file
    )

    print(

        "Reports saved:",

        REPORT_DIR
    )

    print("\n" + "=" * 70)

    print(

        "PERSONALIZED FOOD "
        "RECOMMENDATION ENGINE COMPLETED"
    )

    print("=" * 70)


# ==========================================================
# 17. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":

    main()
