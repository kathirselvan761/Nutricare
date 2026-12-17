
from pathlib import Path
import json
import time

import joblib
import optuna
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.model_selection import GroupKFold
from sklearn.utils.class_weight import compute_sample_weight

from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix
)

# =====================================================
# NUTRICARE AI
# STEP 11.7 - HEALTH TREND MODEL OPTIMIZATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = BASE_DIR / "data" / "splits" / "model3_health"

ORIGINAL_DIR = BASE_DIR / "models" / "model3_health"

OUTPUT_DIR = (
    BASE_DIR / "models" / "optimized" / "model3_health"
)

REPORT_DIR = (
    BASE_DIR / "reports" / "optimization" / "model3_health"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
N_TRIALS = 20
N_FOLDS = 3
N_JOBS = 2

TARGET = "next_quarter_health_trend"
CURRENT_TREND = "health_trend"

CLASSES = [
    "declining",
    "improving",
    "stable"
]

LABEL_MAPPING = {
    label: index
    for index, label in enumerate(CLASSES)
}

REVERSE_MAPPING = {
    index: label
    for label, index in LABEL_MAPPING.items()
}

optuna.logging.set_verbosity(
    optuna.logging.WARNING
)

print("=" * 65)
print("NUTRICARE AI - HEALTH TREND MODEL OPTIMIZATION")
print("=" * 65)

# =====================================================
# 1. LOAD ORIGINAL MODEL AND METADATA
# =====================================================

metadata_path = ORIGINAL_DIR / "model_metadata.json"

original_model_path = (
    ORIGINAL_DIR / "health_trend_model.joblib"
)

for path in [metadata_path, original_model_path]:

    if not path.exists():

        raise FileNotFoundError(
            f"Required file not found: {path}"
        )

with open(metadata_path, encoding="utf-8") as file:

    metadata = json.load(file)

original_model = joblib.load(original_model_path)

feature_columns = metadata.get("feature_columns")

if not isinstance(feature_columns, list) or not feature_columns:

    raise ValueError(
        "Missing or invalid feature_columns metadata"
    )

if len(feature_columns) != len(set(feature_columns)):

    raise ValueError("Duplicate feature columns")

numeric_features = metadata.get(
    "numeric_features", []
) or []

categorical_features = metadata.get(
    "categorical_features", []
) or []

print("\nORIGINAL MODEL")
print("Algorithm:", metadata.get("model_name"))
print("Input features:", len(feature_columns))

print("\nORIGINAL FEATURE COLUMNS")

for index, column in enumerate(feature_columns, start=1):

    print(f"{index}. {column}")

# =====================================================
# 2. LOAD TRAINING AND VALIDATION DATA
# =====================================================

train_path = SPLIT_DIR / "train.csv"
validation_path = SPLIT_DIR / "validation.csv"

for path in [train_path, validation_path]:

    if not path.exists():

        raise FileNotFoundError(
            f"Dataset not found: {path}"
        )

train_df = pd.read_csv(
    train_path,
    dtype={"user_id": "string"},
    low_memory=False
)

validation_df = pd.read_csv(
    validation_path,
    dtype={"user_id": "string"},
    low_memory=False
)

print("\nDATASET INFORMATION")
print("Training rows:", len(train_df))
print("Validation rows:", len(validation_df))
print("Test dataset used: NO")

# =====================================================
# 3. VERIFY REQUIRED COLUMNS
# =====================================================

required_columns = list(dict.fromkeys(

    feature_columns + [
        "user_id",
        TARGET,
        CURRENT_TREND
    ]

))

for name, frame in [
    ("Training", train_df),
    ("Validation", validation_df)
]:

    missing_columns = [

        column
        for column in required_columns
        if column not in frame.columns

    ]

    if missing_columns:

        raise ValueError(
            f"{name}: Missing columns {missing_columns}"
        )

    if frame["user_id"].isna().any():

        raise ValueError(
            f"{name}: Missing user IDs"
        )

# =====================================================
# 4. USER DATA LEAKAGE VERIFICATION
# =====================================================

train_users = set(train_df["user_id"])

validation_users = set(
    validation_df["user_id"]
)

overlap = train_users & validation_users

if overlap:

    raise ValueError(
        f"User leakage detected: {len(overlap)} users"
    )

print("Training users:", len(train_users))
print("Validation users:", len(validation_users))
print("User overlap:", len(overlap))

# =====================================================
# 5. FEATURE LEAKAGE CHECK
# =====================================================

blocked_features = {
    "user_id",
    TARGET,
    "is_synthetic",
    "data_source"
}

invalid_features = [

    column
    for column in feature_columns

    if column in blocked_features

    or column.lower().startswith(
        ("next_", "future_", "target_")
    )

]

if invalid_features:

    raise ValueError(
        f"Potential target leakage: {invalid_features}"
    )

print("\nFeature name leakage check: SUCCESS")

# =====================================================
# 6. AUTOMATIC FEATURE TYPE IDENTIFICATION
# =====================================================

print("\nFEATURE METADATA VERIFICATION")

if not isinstance(numeric_features, list):

    numeric_features = []

if not isinstance(categorical_features, list):

    categorical_features = []

numeric_features = [

    column
    for column in numeric_features
    if column in feature_columns

]

categorical_features = [

    column
    for column in categorical_features
    if column in feature_columns

]

if set(numeric_features) & set(categorical_features):

    raise ValueError(
        "Overlapping feature types in metadata"
    )

identified_features = (

    set(numeric_features)
    | set(categorical_features)

)

missing_feature_types = [

    column
    for column in feature_columns
    if column not in identified_features

]

for column in missing_feature_types:

    series = train_df[column]

    if series.dropna().empty:

        raise ValueError(
            f"All values missing for feature: {column}"
        )

    if pd.api.types.is_bool_dtype(series):

        categorical_features.append(column)

    elif pd.api.types.is_numeric_dtype(series):

        numeric_features.append(column)

    else:

        converted = pd.to_numeric(
            series.dropna(),
            errors="coerce"
        )

        if converted.notna().all():

            numeric_features.append(column)

        else:

            categorical_features.append(column)

numeric_features = [

    column
    for column in feature_columns
    if column in numeric_features

]

categorical_features = [

    column
    for column in feature_columns
    if column in categorical_features

]

if (

    set(numeric_features)
    | set(categorical_features)

) != set(feature_columns):

    raise ValueError(
        "Feature identification failed"
    )

print("\nNUMERIC FEATURES")

for column in numeric_features:

    print(column)

print("\nCATEGORICAL FEATURES")

for column in categorical_features:

    print(column)

print("\nFINAL FEATURE SUMMARY")
print("Numeric features:", len(numeric_features))
print("Categorical features:", len(categorical_features))
print("Total features:", len(feature_columns))
print("Feature verification: SUCCESS")

feature_report = pd.DataFrame({

    "feature": feature_columns,

    "feature_type": [

        "numeric"
        if column in numeric_features
        else "categorical"

        for column in feature_columns

    ]

})

feature_report.to_csv(

    REPORT_DIR / "feature_identification.csv",

    index=False

)

# =====================================================
# 7. PREPARE INPUT FEATURES
# =====================================================

def prepare_features(frame):

    X = frame[feature_columns].copy()

    for column in numeric_features:

        X[column] = pd.to_numeric(

            X[column],
            errors="coerce"

        ).replace(

            [np.inf, -np.inf],
            np.nan

        )

    for column in categorical_features:

        X[column] = (

            X[column]
            .astype("string")
            .str.strip()
            .str.lower()
            .replace("", pd.NA)
            .fillna("unknown")
            .astype(str)

        )

    return X


X_train = prepare_features(train_df)

X_validation = prepare_features(validation_df)

# =====================================================
# 8. TARGET PREPARATION
# =====================================================

def normalize_labels(series):

    return (

        series.astype("string")
        .str.strip()
        .str.lower()

    )


y_train_labels = normalize_labels(
    train_df[TARGET]
)

y_validation_labels = normalize_labels(
    validation_df[TARGET]
)

for name, labels in [

    ("Training", y_train_labels),
    ("Validation", y_validation_labels)

]:

    if labels.isna().any():

        raise ValueError(
            f"{name}: Missing target labels"
        )

    unknown = set(labels.unique()) - set(CLASSES)

    if unknown:

        raise ValueError(
            f"{name}: Unknown target labels {unknown}"
        )

    missing = set(CLASSES) - set(labels.unique())

    if missing:

        raise ValueError(
            f"{name}: Missing target classes {missing}"
        )

y_train = y_train_labels.map(
    LABEL_MAPPING
).astype(int)

y_validation = y_validation_labels.map(
    LABEL_MAPPING
).astype(int)

groups = train_df["user_id"].astype(str)

print("\nLABEL MAPPING")
print(LABEL_MAPPING)

print("\nTRAINING TARGET DISTRIBUTION")
print(y_train_labels.value_counts().to_string())

print("\nVALIDATION TARGET DISTRIBUTION")
print(y_validation_labels.value_counts().to_string())

# =====================================================
# 9. CREATE PREPROCESSING PIPELINE
# =====================================================

def create_preprocessor():

    transformers = []

    if numeric_features:

        numeric_pipeline = Pipeline([

            (
                "imputer",
                SimpleImputer(
                    strategy="median",
                    add_indicator=True
                )
            )

        ])

        transformers.append((

            "numeric",
            numeric_pipeline,
            numeric_features

        ))

    if categorical_features:

        categorical_pipeline = Pipeline([

            (
                "encoder",
                OneHotEncoder(
                    handle_unknown="ignore",
                    min_frequency=5
                )
            )

        ])

        transformers.append((

            "categorical",
            categorical_pipeline,
            categorical_features

        ))

    return ColumnTransformer(

        transformers=transformers,

        remainder="drop"

    )

# =====================================================
# 10. USER-GROUPED CROSS VALIDATION
# =====================================================

cv = GroupKFold(n_splits=N_FOLDS)

cv_splits = list(

    cv.split(
        X_train,
        y_train,
        groups
    )

)

for fold, (train_index, val_index) in enumerate(

    cv_splits,
    start=1

):

    fold_train_users = set(
        groups.iloc[train_index]
    )

    fold_val_users = set(
        groups.iloc[val_index]
    )

    if fold_train_users & fold_val_users:

        raise ValueError(
            "Cross-validation user leakage detected"
        )

    if set(y_train.iloc[train_index]) != set(range(len(CLASSES))):

        raise ValueError(
            f"Fold {fold}: Missing training classes"
        )

    if set(y_train.iloc[val_index]) != set(range(len(CLASSES))):

        raise ValueError(
            f"Fold {fold}: Missing validation classes"
        )

    print(f"CV Fold {fold}: User overlap = 0")

# =====================================================
# 11. EVALUATION FUNCTIONS
# =====================================================

def calculate_metrics(name, predictions):

    predictions = np.asarray(
        predictions,
        dtype=str
    )

    if not set(predictions).issubset(set(CLASSES)):

        raise ValueError(
            f"{name}: Invalid prediction labels"
        )

    return {

        "model": name,

        "accuracy": float(

            accuracy_score(
                y_validation_labels,
                predictions
            )

        ),

        "balanced_accuracy": float(

            balanced_accuracy_score(
                y_validation_labels,
                predictions
            )

        ),

        "macro_f1": float(

            f1_score(
                y_validation_labels,
                predictions,
                labels=CLASSES,
                average="macro",
                zero_division=0
            )

        ),

        "weighted_f1": float(

            f1_score(
                y_validation_labels,
                predictions,
                labels=CLASSES,
                average="weighted",
                zero_division=0
            )

        )

    }

# =====================================================
# 12. BASELINE EVALUATION
# =====================================================

majority_class = y_train_labels.mode().iloc[0]

dummy_predictions = np.full(

    len(y_validation_labels),

    majority_class

)

dummy_metrics = calculate_metrics(

    "dummy_majority_baseline",

    dummy_predictions

)

persistence_predictions = normalize_labels(

    validation_df[CURRENT_TREND]

)

if persistence_predictions.isna().any():

    raise ValueError(
        "Missing persistence baseline labels"
    )

if not set(persistence_predictions).issubset(set(CLASSES)):

    raise ValueError(
        "Invalid persistence baseline labels"
    )

persistence_metrics = calculate_metrics(

    "persistence_baseline",

    persistence_predictions

)

dummy_f1 = dummy_metrics["macro_f1"]

persistence_f1 = persistence_metrics["macro_f1"]

print("\nBASELINE PERFORMANCE")

print(
    "Dummy baseline Macro F1:",
    round(dummy_f1, 6)
)

print(
    "Persistence baseline Macro F1:",
    round(persistence_f1, 6)
)

# =====================================================
# 13. ORIGINAL MODEL PREDICTION DECODING
# =====================================================

def decode_original_predictions(predictions):

    predictions = np.asarray(predictions)

    normalized = np.array([

        str(value).strip().lower()

        for value in predictions

    ])

    # Original model already returns string labels

    if set(normalized).issubset(set(CLASSES)):

        return normalized

    # Recover original encoding only from explicit metadata

    original_mapping = metadata.get("label_mapping")

    if isinstance(original_mapping, dict):

        if set(original_mapping.keys()) == set(CLASSES):

            reverse = {

                str(int(value)): label

                for label, value in original_mapping.items()

            }

        elif set(map(str, original_mapping.values())) == set(CLASSES):

            reverse = {

                str(int(key)): str(value)

                for key, value in original_mapping.items()

            }

        else:

            reverse = {}

        if reverse:

            decoded = []

            for value in predictions:

                numeric_value = float(value)

                if not numeric_value.is_integer():

                    raise ValueError(
                        "Non-integer encoded prediction"
                    )

                key = str(int(numeric_value))

                if key not in reverse:

                    raise ValueError(
                        f"Unknown encoded label: {key}"
                    )

                decoded.append(reverse[key])

            return np.asarray(decoded)

    # Support an explicitly stored ordered label list

    original_classes = metadata.get("label_classes")

    if original_classes is None:

        original_classes = metadata.get("class_names")

    if (

        isinstance(original_classes, list)

        and len(original_classes) == len(CLASSES)

        and set(original_classes) == set(CLASSES)

    ):

        decoded = []

        for value in predictions:

            numeric_value = float(value)

            if not numeric_value.is_integer():

                raise ValueError(
                    "Invalid encoded class"
                )

            index = int(numeric_value)

            if not 0 <= index < len(original_classes):

                raise ValueError(
                    "Encoded class outside valid range"
                )

            decoded.append(original_classes[index])

        return np.asarray(decoded)

    raise ValueError(

        "Cannot decode original model predictions safely. "
        "Inspect the original model metadata or label encoder."

    )

# =====================================================
# 14. ORIGINAL MODEL EVALUATION
# =====================================================

try:

    original_predictions = original_model.predict(
        X_validation
    )

    original_predictions = decode_original_predictions(
        original_predictions
    )

except Exception as error:

    raise RuntimeError(

        "Original model input or label compatibility failed. "
        "Check original preprocessing and label metadata."

    ) from error

original_metrics = calculate_metrics(

    "original_random_forest",

    original_predictions

)

original_f1 = original_metrics["macro_f1"]

results = [

    dummy_metrics,

    persistence_metrics,

    original_metrics

]

print("\nORIGINAL MODEL PERFORMANCE")

for key, value in original_metrics.items():

    if key != "model":

        print(f"{key}: {value:.6f}")

# =====================================================
# 15. BUILD CANDIDATE MODELS
# =====================================================

def build_model(algorithm, params):

    if algorithm == "random_forest":

        estimator = RandomForestClassifier(

            **params,

            random_state=RANDOM_STATE,

            n_jobs=N_JOBS

        )

    elif algorithm == "xgboost":

        estimator = XGBClassifier(

            **params,

            objective="multi:softprob",

            num_class=len(CLASSES),

            eval_metric="mlogloss",

            tree_method="hist",

            random_state=RANDOM_STATE,

            n_jobs=N_JOBS

        )

    elif algorithm == "lightgbm":

        estimator = LGBMClassifier(

            **params,

            objective="multiclass",

            num_class=len(CLASSES),

            random_state=RANDOM_STATE,

            n_jobs=N_JOBS,

            verbosity=-1

        )

    else:

        raise ValueError(
            f"Unknown algorithm: {algorithm}"
        )

    return Pipeline([

        (
            "preprocessor",
            create_preprocessor()
        ),

        (
            "classifier",
            estimator
        )

    ])

# =====================================================
# 16. OPTUNA PARAMETER SEARCH
# =====================================================

def suggest_parameters(trial, algorithm):

    if algorithm == "random_forest":

        return {

            "n_estimators":

                trial.suggest_int(
                    "n_estimators",
                    100, 300,
                    step=50
                ),

            "max_depth":

                trial.suggest_int(
                    "max_depth",
                    4, 20
                ),

            "min_samples_leaf":

                trial.suggest_int(
                    "min_samples_leaf",
                    2, 25
                ),

            "min_samples_split":

                trial.suggest_int(
                    "min_samples_split",
                    5, 40
                ),

            "max_features":

                trial.suggest_categorical(
                    "max_features",
                    ["sqrt", 0.5, 1.0]
                )

        }

    elif algorithm == "xgboost":

        return {

            "n_estimators":

                trial.suggest_int(
                    "n_estimators",
                    100, 300,
                    step=50
                ),

            "max_depth":

                trial.suggest_int(
                    "max_depth",
                    3, 8
                ),

            "learning_rate":

                trial.suggest_float(
                    "learning_rate",
                    0.01, 0.2,
                    log=True
                ),

            "subsample":

                trial.suggest_float(
                    "subsample",
                    0.6, 1.0
                ),

            "colsample_bytree":

                trial.suggest_float(
                    "colsample_bytree",
                    0.6, 1.0
                ),

            "min_child_weight":

                trial.suggest_int(
                    "min_child_weight",
                    1, 15
                ),

            "reg_lambda":

                trial.suggest_float(
                    "reg_lambda",
                    0.1, 10,
                    log=True
                )

        }

    elif algorithm == "lightgbm":

        return {

            "n_estimators":

                trial.suggest_int(
                    "n_estimators",
                    100, 300,
                    step=50
                ),

            "num_leaves":

                trial.suggest_int(
                    "num_leaves",
                    7, 63
                ),

            "learning_rate":

                trial.suggest_float(
                    "learning_rate",
                    0.01, 0.2,
                    log=True
                ),

            "min_child_samples":

                trial.suggest_int(
                    "min_child_samples",
                    10, 100
                ),

            "colsample_bytree":

                trial.suggest_float(
                    "colsample_bytree",
                    0.6, 1.0
                ),

            "reg_lambda":

                trial.suggest_float(
                    "reg_lambda",
                    0.1, 10,
                    log=True
                )

        }

    raise ValueError("Unknown algorithm")


def objective(trial, algorithm):

    params = suggest_parameters(
        trial,
        algorithm
    )

    weight_mode = trial.suggest_categorical(

        "weight_mode",

        ["none", "balanced"]

    )

    fold_scores = []

    for fold, (train_index, val_index) in enumerate(

        cv_splits,

        start=1

    ):

        X_fold_train = X_train.iloc[train_index]

        X_fold_val = X_train.iloc[val_index]

        y_fold_train = y_train.iloc[train_index]

        y_fold_val = y_train.iloc[val_index]

        model = build_model(
            algorithm,
            params
        )

        fit_params = {}

        if weight_mode == "balanced":

            # Calculate weights only from this training fold

            sample_weights = compute_sample_weight(

                class_weight="balanced",

                y=y_fold_train

            )

            fit_params["classifier__sample_weight"] = (

                sample_weights

            )

        model.fit(

            X_fold_train,

            y_fold_train,

            **fit_params

        )

        predictions = model.predict(X_fold_val)

        score = f1_score(

            y_fold_val,

            predictions,

            labels=list(range(len(CLASSES))),

            average="macro",

            zero_division=0

        )

        fold_scores.append(float(score))

    mean_score = float(np.mean(fold_scores))

    trial.set_user_attr(

        "cv_std",

        float(np.std(fold_scores))

    )

    print(

        f"{algorithm} | "
        f"Trial {trial.number + 1}/{N_TRIALS} | "
        f"CV Macro F1: {mean_score:.6f}",

        flush=True

    )

    return mean_score

# =====================================================
# 17. OPTIMIZE THREE ALGORITHMS
# =====================================================

algorithms = [

    "random_forest",

    "xgboost",

    "lightgbm"

]

best_model = original_model

best_model_name = "original_random_forest"

best_validation_f1 = original_f1

best_parameters = {}

best_predictions = original_predictions

best_label_mode = "original"

best_weight_mode = None

for algorithm in algorithms:

    print("\n" + "=" * 65)
    print("OPTIMIZING:", algorithm.upper())
    print("=" * 65)

    start_time = time.perf_counter()

    study = optuna.create_study(

        direction="maximize",

        sampler=optuna.samplers.TPESampler(
            seed=RANDOM_STATE
        )

    )

    study.optimize(

        lambda trial: objective(
            trial,
            algorithm
        ),

        n_trials=N_TRIALS,

        n_jobs=1

    )

    print("\nBest CV Macro F1:", study.best_value)
    print("Best parameters:", study.best_params)

    study.trials_dataframe().to_csv(

        REPORT_DIR /
        f"{algorithm}_optimization_trials.csv",

        index=False

    )

    params = study.best_params.copy()

    weight_mode = params.pop("weight_mode")

    candidate = build_model(

        algorithm,

        params

    )

    fit_params = {}

    if weight_mode == "balanced":

        fit_params["classifier__sample_weight"] = (

            compute_sample_weight(

                class_weight="balanced",

                y=y_train

            )

        )

    # Train on training data only

    candidate.fit(

        X_train,

        y_train,

        **fit_params

    )

    encoded_predictions = candidate.predict(

        X_validation

    )

    predictions = np.array([

        REVERSE_MAPPING[int(value)]

        for value in encoded_predictions

    ])

    metrics = calculate_metrics(

        f"optimized_{algorithm}",

        predictions

    )

    metrics["cv_macro_f1"] = float(

        study.best_value

    )

    metrics["weight_mode"] = weight_mode

    metrics["optimization_seconds"] = float(

        time.perf_counter() - start_time

    )

    results.append(metrics)

    with open(

        REPORT_DIR /
        f"{algorithm}_best_parameters.json",

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(

            study.best_params,

            file,

            indent=4

        )

    print("\nVALIDATION PERFORMANCE")

    for key, value in metrics.items():

        if isinstance(value, (int, float)):

            print(f"{key}: {value:.6f}")

        else:

            print(f"{key}: {value}")

    # Higher Macro F1 is better

    if metrics["macro_f1"] > best_validation_f1:

        best_model = candidate

        best_model_name = f"optimized_{algorithm}"

        best_validation_f1 = metrics["macro_f1"]

        best_parameters = study.best_params.copy()

        best_predictions = predictions

        best_label_mode = "encoded"

        best_weight_mode = weight_mode

# =====================================================
# 18. FINAL MODEL COMPARISON
# =====================================================

results_df = pd.DataFrame(results).sort_values(

    "macro_f1",

    ascending=False

)

results_df.to_csv(

    REPORT_DIR / "optimization_comparison.csv",

    index=False

)

print("\nFINAL OPTIMIZATION COMPARISON")

print(

    results_df.round(6).to_string(

        index=False

    )

)

# =====================================================
# 19. CALCULATE IMPROVEMENT
# =====================================================

absolute_improvement = (

    best_validation_f1 - original_f1

)

relative_improvement = (

    absolute_improvement / original_f1 * 100

    if original_f1 > 0

    else 0

)

improved = bool(

    best_validation_f1 > original_f1

)

baseline_passed = bool(

    best_validation_f1 > dummy_f1

    and

    best_validation_f1 > persistence_f1

)

final_metrics = calculate_metrics(

    best_model_name,

    best_predictions

)

# =====================================================
# 20. CLASSIFICATION REPORT
# =====================================================

class_report = classification_report(

    y_validation_labels,

    best_predictions,

    labels=CLASSES,

    output_dict=True,

    zero_division=0

)

class_report_df = pd.DataFrame(

    class_report

).transpose()

class_report_df.to_csv(

    REPORT_DIR / "classification_report.csv"

)

print("\nCLASSIFICATION REPORT")

print(

    class_report_df.round(6).to_string()

)

# =====================================================
# 21. CONFUSION MATRIX
# =====================================================

matrix = confusion_matrix(

    y_validation_labels,

    best_predictions,

    labels=CLASSES

)

matrix_df = pd.DataFrame(

    matrix,

    index=[

        f"actual_{label}"

        for label in CLASSES

    ],

    columns=[

        f"predicted_{label}"

        for label in CLASSES

    ]

)

matrix_df.to_csv(

    REPORT_DIR / "confusion_matrix.csv"

)

print("\nCONFUSION MATRIX")

print(matrix_df.to_string())

# =====================================================
# 22. SAVE SELECTED MODEL
# =====================================================

model_path = (

    OUTPUT_DIR / "health_trend_model.joblib"

)

joblib.dump(

    best_model,

    model_path,

    compress=3

)

# =====================================================
# 23. VERIFY SAVED MODEL
# =====================================================

loaded_model = joblib.load(model_path)

sample = X_validation.head(20)

before = best_model.predict(sample)

after = loaded_model.predict(sample)

if not np.array_equal(before, after):

    raise ValueError(

        "Saved model verification failed"

    )

print("\nSaved model verification: SUCCESS")

# =====================================================
# 24. SAVE OPTIMIZED METADATA
# =====================================================

optimized_metadata = {

    **metadata,

    "model_name": best_model_name,

    "feature_columns": feature_columns,

    "numeric_features": numeric_features,

    "categorical_features": categorical_features,

    "feature_count": len(feature_columns),

    "target_column": TARGET,

    "task_type": "multiclass_classification",

    "selection_metric": "macro_f1",

    "original_validation_macro_f1":

        float(original_f1),

    "validation_macro_f1":

        float(best_validation_f1),

    "validation_accuracy":

        final_metrics["accuracy"],

    "validation_balanced_accuracy":

        final_metrics["balanced_accuracy"],

    "validation_weighted_f1":

        final_metrics["weighted_f1"],

    "dummy_baseline_macro_f1":

        float(dummy_f1),

    "persistence_baseline_macro_f1":

        float(persistence_f1),

    "absolute_improvement":

        float(absolute_improvement),

    "relative_improvement_percent":

        float(relative_improvement),

    "optimization_improved": improved,

    "baseline_passed": baseline_passed,

    "best_parameters": best_parameters,

    "weight_mode": best_weight_mode,

    "optimization_method": "Optuna TPE",

    "cross_validation": "GroupKFold",

    "cross_validation_folds": N_FOLDS,

    "trials_per_algorithm": N_TRIALS,

    "prediction_label_mode": best_label_mode,

    "output_labels": CLASSES,

    "feature_type_inference_used":

        bool(missing_feature_types),

    "test_data_used_for_tuning": False,

    "test_evaluation_completed": False,

    "fresh_holdout_required": True,

    "is_synthetic": True,

    "clinical_validation": False,

    "deployment_ready": False

}

# Only replace original encoding metadata when a new
# encoded candidate is selected.

if best_label_mode == "encoded":

    optimized_metadata["label_mapping"] = LABEL_MAPPING

    optimized_metadata["label_classes"] = CLASSES

    optimized_metadata["class_names"] = CLASSES

    optimized_metadata["reverse_label_mapping"] = {

        str(key): value

        for key, value in REVERSE_MAPPING.items()

    }

with open(

    OUTPUT_DIR / "model_metadata.json",

    "w",

    encoding="utf-8"

) as file:

    json.dump(

        optimized_metadata,

        file,

        indent=4

    )

# =====================================================
# 25. SAVE VALIDATION PREDICTIONS
# =====================================================

prediction_report = pd.DataFrame({

    "user_id":

        validation_df["user_id"],

    "actual_health_trend":

        y_validation_labels,

    "predicted_health_trend":

        best_predictions,

    "prediction_correct":

        y_validation_labels.to_numpy() == best_predictions,

    "is_synthetic":

        True

})

prediction_report.to_csv(

    REPORT_DIR / "validation_predictions.csv",

    index=False

)

# =====================================================
# 26. FINAL SUMMARY
# =====================================================

print("\n" + "=" * 65)

print("FINAL HEALTH MODEL OPTIMIZATION SUMMARY")

print("=" * 65)

print("Original model: Random Forest")

print("Selected model:", best_model_name)

print("Total input features:", len(feature_columns))

print("Numeric features:", len(numeric_features))

print(
    "Categorical features:",
    len(categorical_features)
)

print("Feature metadata verification: SUCCESS")

print(

    "Original validation Macro F1:",

    round(original_f1, 6)

)

print(

    "Selected validation Macro F1:",

    round(best_validation_f1, 6)

)

print(

    "Validation accuracy:",

    round(final_metrics["accuracy"], 6)

)

print(

    "Validation balanced accuracy:",

    round(final_metrics["balanced_accuracy"], 6)

)

print(

    "Dummy baseline Macro F1:",

    round(dummy_f1, 6)

)

print(

    "Persistence baseline Macro F1:",

    round(persistence_f1, 6)

)

print(

    "Relative improvement:",

    round(relative_improvement, 2),

    "%"

)

print("Optimization improved:", improved)

print("Outperformed both baselines:", baseline_passed)

print("Original model preserved: YES")

print("Saved model verification: SUCCESS")

print("Test data used for tuning: NO")

print("Fresh holdout evaluation: PENDING")

print("Clinical deployment: NOT APPROVED")

if not baseline_passed:

    print(

        "WARNING: Selected model did not outperform "
        "both baselines. Do not deploy."

    )

print("Model saved:", model_path)

print("Reports saved:", REPORT_DIR)

print("\n" + "=" * 65)

print("HEALTH MODEL OPTIMIZATION COMPLETED")

print("=" * 65)
