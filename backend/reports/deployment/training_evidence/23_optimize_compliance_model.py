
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
from sklearn.model_selection import GroupKFold, cross_val_score

from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

# =====================================================
# NUTRICARE AI
# STEP 11.6 - COMPLIANCE MODEL OPTIMIZATION
# FULL CORRECTED VERSION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = (
    BASE_DIR / "data" / "splits" / "model2_compliance"
)

ORIGINAL_DIR = (
    BASE_DIR / "models" / "model2_compliance"
)

OUTPUT_DIR = (
    BASE_DIR / "models" / "optimized" / "model2_compliance"
)

REPORT_DIR = (
    BASE_DIR / "reports" / "optimization" / "model2_compliance"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
N_TRIALS = 20
N_FOLDS = 3
N_JOBS = 2

TARGET = "next_week_compliance"

optuna.logging.set_verbosity(
    optuna.logging.WARNING
)

print("=" * 65)
print("NUTRICARE AI - COMPLIANCE MODEL OPTIMIZATION")
print("=" * 65)

# =====================================================
# 1. LOAD ORIGINAL MODEL AND METADATA
# =====================================================

with open(
    ORIGINAL_DIR / "model_metadata.json",
    encoding="utf-8"
) as file:

    metadata = json.load(file)

original_model = joblib.load(
    ORIGINAL_DIR / "dietary_compliance_model.joblib"
)

feature_columns = metadata["feature_columns"]

numeric_features = metadata.get(
    "numeric_features", []
) or []

categorical_features = metadata.get(
    "categorical_features", []
) or []

if not isinstance(feature_columns, list):
    raise ValueError("Invalid feature column metadata")

if not feature_columns:
    raise ValueError("Feature column list is empty")

if len(feature_columns) != len(set(feature_columns)):
    raise ValueError("Duplicate feature columns")

print("\nORIGINAL MODEL")

print("Algorithm:", metadata.get("model_name"))
print("Input features:", len(feature_columns))

print("\nORIGINAL FEATURE COLUMNS")

for index, col in enumerate(
    feature_columns, start=1
):
    print(f"{index}. {col}")

# =====================================================
# 2. LOAD TRAINING AND VALIDATION DATA
# =====================================================

train_df = pd.read_csv(
    SPLIT_DIR / "train.csv",
    dtype={"user_id": "string"},
    low_memory=False
)

validation_df = pd.read_csv(
    SPLIT_DIR / "validation.csv",
    dtype={"user_id": "string"},
    low_memory=False
)

print("\nDATASET INFORMATION")

print("Training rows:", len(train_df))
print("Validation rows:", len(validation_df))
print("Test dataset used: NO")

# =====================================================
# 3. VERIFY USER LEAKAGE
# =====================================================

if train_df["user_id"].isna().any():
    raise ValueError("Missing training user IDs")

if validation_df["user_id"].isna().any():
    raise ValueError("Missing validation user IDs")

train_users = set(train_df["user_id"])
validation_users = set(validation_df["user_id"])

overlap = train_users & validation_users

if overlap:
    raise ValueError("User leakage detected")

print("Training users:", len(train_users))
print("Validation users:", len(validation_users))
print("User overlap:", len(overlap))

# =====================================================
# 4. VERIFY REQUIRED FEATURES
# =====================================================

required_columns = feature_columns + [
    TARGET,
    "health_compliance_rate"
]

for name, frame in [
    ("Training", train_df),
    ("Validation", validation_df)
]:

    missing = [
        col for col in required_columns
        if col not in frame.columns
    ]

    if missing:

        raise ValueError(
            f"{name}: Missing columns {missing}"
        )

# =====================================================
# 5. DATA LEAKAGE FEATURE CHECK
# =====================================================

blocked_features = {
    "user_id",
    TARGET,
    "is_synthetic",
    "data_source"
}

invalid_features = [

    col for col in feature_columns

    if col in blocked_features

    or col.lower().startswith(
        ("next_", "future_", "target_")
    )

]

if invalid_features:

    raise ValueError(
        f"Potential data leakage: {invalid_features}"
    )

print("\nFeature name leakage check: SUCCESS")

# =====================================================
# 6. FIX INCOMPLETE FEATURE METADATA
# =====================================================

print("\nFEATURE METADATA VERIFICATION")

print(
    "Expected features:",
    len(feature_columns)
)

print(
    "Metadata numeric features:",
    numeric_features
)

print(
    "Metadata categorical features:",
    categorical_features
)

# Check metadata format

if not isinstance(numeric_features, list):
    numeric_features = []

if not isinstance(categorical_features, list):
    categorical_features = []

# Preserve valid existing feature definitions

numeric_features = [

    col for col in numeric_features

    if col in feature_columns

]

categorical_features = [

    col for col in categorical_features

    if col in feature_columns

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

    col for col in feature_columns

    if col not in identified_features

]

# Identify missing feature types using training data

if missing_feature_types:

    print("\nIdentifying missing feature types...")

    for col in missing_feature_types:

        series = train_df[col]

        if series.dropna().empty:

            raise ValueError(
                f"All values missing for feature: {col}"
            )

        if pd.api.types.is_bool_dtype(series):

            categorical_features.append(col)

            print(f"{col}: categorical")

        elif pd.api.types.is_numeric_dtype(series):

            numeric_features.append(col)

            print(f"{col}: numeric")

        else:

            non_missing = series.dropna()

            converted = pd.to_numeric(
                non_missing,
                errors="coerce"
            )

            if converted.notna().all():

                numeric_features.append(col)

                print(f"{col}: numeric")

            else:

                categorical_features.append(col)

                print(f"{col}: categorical")

# Preserve original feature order

numeric_features = [

    col for col in feature_columns

    if col in numeric_features

]

categorical_features = [

    col for col in feature_columns

    if col in categorical_features

]

# Final feature verification

if set(numeric_features) & set(categorical_features):

    raise ValueError(
        "Overlapping feature types"
    )

if (

    set(numeric_features)

    | set(categorical_features)

) != set(feature_columns):

    raise ValueError(
        "Automatic feature identification failed"
    )

print("\nNUMERIC FEATURES")

for index, col in enumerate(
    numeric_features, start=1
):
    print(f"{index}. {col}")

print("\nCATEGORICAL FEATURES")

for index, col in enumerate(
    categorical_features, start=1
):
    print(f"{index}. {col}")

print("\nFINAL FEATURE SUMMARY")

print("Numeric features:", len(numeric_features))

print(
    "Categorical features:",
    len(categorical_features)
)

print("Total features:", len(feature_columns))

print("Feature verification: SUCCESS")

# Save feature identification report

feature_report = pd.DataFrame({

    "feature": feature_columns,

    "feature_type": [

        "numeric"
        if col in numeric_features
        else "categorical"

        for col in feature_columns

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

    for col in numeric_features:

        X[col] = pd.to_numeric(

            X[col],

            errors="coerce"

        ).replace(

            [np.inf, -np.inf],

            np.nan

        )

    for col in categorical_features:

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


X_train = prepare_features(train_df)

X_validation = prepare_features(
    validation_df
)

y_train = pd.to_numeric(

    train_df[TARGET],

    errors="raise"

)

y_validation = pd.to_numeric(

    validation_df[TARGET],

    errors="raise"

)

for name, target in [

    ("Training", y_train),

    ("Validation", y_validation)

]:

    if target.isna().any():

        raise ValueError(
            f"{name}: Missing target values"
        )

    if not target.between(0, 1).all():

        raise ValueError(
            f"{name}: Target outside 0-1 range"
        )

groups = train_df["user_id"].astype(str)

print("\nTRAINING TARGET SUMMARY")

print(y_train.describe().to_string())

print("\nVALIDATION TARGET SUMMARY")

print(y_validation.describe().to_string())

# =====================================================
# 8. CREATE PREPROCESSING PIPELINE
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
# 9. USER-GROUPED CROSS VALIDATION
# =====================================================

cv = GroupKFold(

    n_splits=N_FOLDS

)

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
            "Cross-validation user leakage"
        )

    print(
        f"CV Fold {fold}: User overlap = 0"
    )

# =====================================================
# 10. EVALUATION FUNCTIONS
# =====================================================

def calculate_metrics(name, predictions):

    predictions = np.asarray(

        predictions,

        dtype=float

    )

    if not np.isfinite(predictions).all():

        raise ValueError(
            f"{name}: Invalid predictions"
        )

    predictions = np.clip(

        predictions,

        0,

        1

    )

    mae = mean_absolute_error(

        y_validation,

        predictions

    )

    rmse = np.sqrt(

        mean_squared_error(

            y_validation,

            predictions

        )

    )

    return {

        "model": name,

        "mae": float(mae),

        "rmse": float(rmse),

        "r2_score": float(

            r2_score(

                y_validation,

                predictions

            )

        ),

        "error_percentage_points":

            float(mae * 100)

    }


def evaluate_model(name, model):

    predictions = model.predict(

        X_validation

    )

    return calculate_metrics(

        name,

        predictions

    )

# =====================================================
# 11. BASELINE EVALUATION
# =====================================================

dummy_predictions = np.full(

    len(y_validation),

    y_train.median()

)

dummy_metrics = calculate_metrics(

    "dummy_median_baseline",

    dummy_predictions

)

persistence_predictions = pd.to_numeric(

    validation_df["health_compliance_rate"],

    errors="coerce"

)

if (

    persistence_predictions.isna().any()

    or not persistence_predictions.between(
        0, 1
    ).all()

):

    raise ValueError(
        "Invalid persistence baseline values"
    )

persistence_metrics = calculate_metrics(

    "persistence_baseline",

    persistence_predictions

)

dummy_mae = dummy_metrics["mae"]

persistence_mae = persistence_metrics["mae"]

print("\nBASELINE PERFORMANCE")

print(

    "Dummy baseline MAE:",

    round(dummy_mae, 6)

)

print(

    "Persistence baseline MAE:",

    round(persistence_mae, 6)

)

# =====================================================
# 12. ORIGINAL MODEL EVALUATION
# =====================================================

# Use the original model's existing preprocessing.
# If input compatibility fails, stop instead of
# silently comparing incompatible model inputs.

try:

    original_metrics = evaluate_model(

        "original_random_forest",

        original_model

    )

except Exception as error:

    raise RuntimeError(

        "Original model input compatibility failed. "

        "Review its preprocessing and feature metadata."

    ) from error

original_mae = original_metrics["mae"]

results = [

    dummy_metrics,

    persistence_metrics,

    original_metrics

]

print("\nORIGINAL MODEL PERFORMANCE")

print(

    "Validation MAE:",

    round(original_mae, 6)

)

print(

    "Error percentage points:",

    round(original_mae * 100, 2)

)

# =====================================================
# 13. MODEL CONSTRUCTION
# =====================================================

def build_model(algorithm, params):

    if algorithm == "random_forest":

        estimator = RandomForestRegressor(

            **params,

            random_state=RANDOM_STATE,

            n_jobs=N_JOBS

        )

    elif algorithm == "xgboost":

        estimator = XGBRegressor(

            **params,

            objective="reg:squarederror",

            eval_metric="mae",

            tree_method="hist",

            random_state=RANDOM_STATE,

            n_jobs=N_JOBS

        )

    elif algorithm == "lightgbm":

        estimator = LGBMRegressor(

            **params,

            objective="regression_l1",

            random_state=RANDOM_STATE,

            n_jobs=N_JOBS,

            verbosity=-1

        )

    else:

        raise ValueError(
            "Unknown algorithm"
        )

    return Pipeline([

        (

            "preprocessor",

            create_preprocessor()

        ),

        (

            "regressor",

            estimator

        )

    ])

# =====================================================
# 14. OPTUNA PARAMETER SEARCH
# =====================================================

def objective(trial, algorithm):

    if algorithm == "random_forest":

        params = {

            "n_estimators":

                trial.suggest_int(

                    "n_estimators",

                    100, 250,

                    step=50

                ),

            "max_depth":

                trial.suggest_int(

                    "max_depth",

                    5, 20

                ),

            "min_samples_leaf":

                trial.suggest_int(

                    "min_samples_leaf",

                    2, 30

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

        params = {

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

                    1, 20

                ),

            "reg_lambda":

                trial.suggest_float(

                    "reg_lambda",

                    0.1, 10,

                    log=True

                )

        }

    elif algorithm == "lightgbm":

        params = {

            "n_estimators":

                trial.suggest_int(

                    "n_estimators",

                    100, 300,

                    step=50

                ),

            "num_leaves":

                trial.suggest_int(

                    "num_leaves",

                    15, 63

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

    else:

        raise ValueError(
            "Unknown optimization algorithm"
        )

    model = build_model(

        algorithm,

        params

    )

    # Keep predictions within 0-1 range

    def clipped_mae(estimator, X, y):

        predictions = np.clip(

            estimator.predict(X),

            0,

            1

        )

        return -mean_absolute_error(

            y,

            predictions

        )

    scores = -cross_val_score(

        model,

        X_train,

        y_train,

        cv=cv_splits,

        scoring=clipped_mae,

        n_jobs=1,

        error_score="raise"

    )

    mean_score = float(scores.mean())

    trial.set_user_attr(

        "cv_std",

        float(scores.std())

    )

    print(

        f"{algorithm} | "

        f"Trial {trial.number + 1}/{N_TRIALS} | "

        f"CV MAE: {mean_score:.6f}",

        flush=True

    )

    return mean_score

# =====================================================
# 15. OPTIMIZE THREE ALGORITHMS
# =====================================================

algorithms = [

    "random_forest",

    "xgboost",

    "lightgbm"

]

best_model = original_model

best_model_name = "original_random_forest"

best_validation_mae = original_mae

best_parameters = {}

for algorithm in algorithms:

    print("\n" + "=" * 65)

    print(

        "OPTIMIZING:",

        algorithm.upper()

    )

    print("=" * 65)

    start_time = time.perf_counter()

    study = optuna.create_study(

        direction="minimize",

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

    print(

        "\nBest CV MAE:",

        study.best_value

    )

    print(

        "Best parameters:",

        study.best_params

    )

    study.trials_dataframe().to_csv(

        REPORT_DIR /

        f"{algorithm}_optimization_trials.csv",

        index=False

    )

    # Train best candidate on training data only

    candidate = build_model(

        algorithm,

        study.best_params

    )

    candidate.fit(

        X_train,

        y_train

    )

    metrics = evaluate_model(

        f"optimized_{algorithm}",

        candidate

    )

    metrics["cv_mae"] = float(

        study.best_value

    )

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

        if key != "model":

            print(f"{key}: {value:.6f}")

    # Lower MAE is better

    if metrics["mae"] < best_validation_mae:

        best_model = candidate

        best_model_name = (

            f"optimized_{algorithm}"

        )

        best_validation_mae = metrics["mae"]

        best_parameters = study.best_params

# =====================================================
# 16. FINAL MODEL COMPARISON
# =====================================================

results_df = pd.DataFrame(

    results

).sort_values(

    "mae",

    ascending=True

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
# 17. CALCULATE IMPROVEMENT
# =====================================================

absolute_improvement = (

    original_mae - best_validation_mae

)

relative_improvement = (

    absolute_improvement /

    original_mae * 100

    if original_mae > 0 else 0

)

improved = bool(

    best_validation_mae < original_mae

)

baseline_passed = bool(

    best_validation_mae < dummy_mae

    and

    best_validation_mae < persistence_mae

)

# =====================================================
# 18. SAVE SELECTED MODEL
# =====================================================

model_path = (

    OUTPUT_DIR /

    "dietary_compliance_model.joblib"

)

joblib.dump(

    best_model,

    model_path,

    compress=3

)

# =====================================================
# 19. VERIFY SAVED MODEL
# =====================================================

loaded_model = joblib.load(

    model_path

)

sample = X_validation.head(20)

before = best_model.predict(

    sample

)

after = loaded_model.predict(

    sample

)

if not np.allclose(before, after):

    raise ValueError(

        "Saved model verification failed"

    )

print("\nSaved model verification: SUCCESS")

# =====================================================
# 20. SAVE CORRECTED OPTIMIZATION METADATA
# =====================================================

optimized_metadata = {

    **metadata,

    "model_name":

        best_model_name,

    "feature_columns":

        feature_columns,

    "numeric_features":

        numeric_features,

    "categorical_features":

        categorical_features,

    "feature_count":

        len(feature_columns),

    "target_column":

        TARGET,

    "original_validation_mae":

        float(original_mae),

    "validation_mae":

        float(best_validation_mae),

    "dummy_baseline_mae":

        float(dummy_mae),

    "persistence_baseline_mae":

        float(persistence_mae),

    "absolute_improvement":

        float(absolute_improvement),

    "relative_improvement_percent":

        float(relative_improvement),

    "optimization_improved":

        improved,

    "baseline_passed":

        baseline_passed,

    "best_parameters":

        best_parameters,

    "optimization_method":

        "Optuna TPE",

    "cross_validation":

        "GroupKFold",

    "cross_validation_folds":

        N_FOLDS,

    "trials_per_algorithm":

        N_TRIALS,

    "prediction_min":

        0.0,

    "prediction_max":

        1.0,

    "prediction_clipping_required":

        True,

    "feature_type_inference_used":

        bool(missing_feature_types),

    "test_data_used_for_tuning":

        False,

    "test_evaluation_completed":

        False,

    "fresh_holdout_required":

        True,

    "is_synthetic":

        True,

    "clinical_validation":

        False,

    "deployment_ready":

        False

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
# 21. SAVE VALIDATION PREDICTIONS
# =====================================================

predictions = np.clip(

    loaded_model.predict(X_validation),

    0,

    1

)

prediction_report = pd.DataFrame({

    "user_id":

        validation_df["user_id"],

    "actual_compliance":

        y_validation,

    "predicted_compliance":

        predictions,

    "absolute_error":

        np.abs(

            y_validation - predictions

        )

})

prediction_report.to_csv(

    REPORT_DIR / "validation_predictions.csv",

    index=False

)

# =====================================================
# 22. FINAL SUMMARY
# =====================================================

print("\n" + "=" * 65)

print("FINAL COMPLIANCE MODEL OPTIMIZATION SUMMARY")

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

    "Original validation MAE:",

    round(original_mae, 6)

)

print(

    "Selected validation MAE:",

    round(best_validation_mae, 6)

)

print(

    "Average error percentage points:",

    round(best_validation_mae * 100, 2)

)

print(

    "Dummy baseline MAE:",

    round(dummy_mae, 6)

)

print(

    "Persistence baseline MAE:",

    round(persistence_mae, 6)

)

print(

    "Relative error reduction:",

    round(relative_improvement, 2),

    "%"

)

print("Optimization improved:", improved)

print(

    "Outperformed both baselines:",

    baseline_passed

)

print("Original model preserved: YES")

print("Saved model verification: SUCCESS")

print("Test data used for tuning: NO")

print("Fresh holdout evaluation: PENDING")

print("Clinical deployment: NOT APPROVED")

if not baseline_passed:

    print(

        "WARNING: Selected model did not "

        "outperform both baselines."

    )

print("Model saved:", model_path)

print("Reports saved:", REPORT_DIR)

print("\n" + "=" * 65)

print("COMPLIANCE MODEL OPTIMIZATION COMPLETED")

print("=" * 65)
