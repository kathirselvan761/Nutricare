
from pathlib import Path
import json
import time
import joblib
import optuna
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder

from sklearn.model_selection import (
    StratifiedGroupKFold,
    cross_val_score
)

from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

# =====================================================
# NUTRICARE AI
# STEP 11.5 - FOOD MODEL OPTIMIZATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SPLIT_DIR = (
    BASE_DIR / "data" / "splits" / "model1_food"
)

ORIGINAL_DIR = (
    BASE_DIR / "models" / "model1_food"
)

OUTPUT_DIR = (
    BASE_DIR / "models" / "optimized" / "model1_food"
)

REPORT_DIR = (
    BASE_DIR / "reports" / "optimization" / "model1_food"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
N_TRIALS = 20
N_FOLDS = 3
N_JOBS = 2

TARGET = "ordered"

optuna.logging.set_verbosity(
    optuna.logging.WARNING
)

print("=" * 65)
print("NUTRICARE AI - FOOD MODEL OPTIMIZATION")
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
    ORIGINAL_DIR / "food_recommendation_model.joblib"
)

feature_columns = metadata["feature_columns"]

numeric_features = metadata.get(
    "numeric_features", []
)

categorical_features = metadata.get(
    "categorical_features", []
)

print("\nORIGINAL MODEL")

print("Algorithm:", metadata["model_name"])
print("Input features:", len(feature_columns))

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

overlap = train_users.intersection(
    validation_users
)

if overlap:
    raise ValueError("User leakage detected")

print("User overlap:", len(overlap))

# =====================================================
# 4. VERIFY FEATURES
# =====================================================

required_columns = feature_columns + [TARGET]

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

# Explicitly block known identifiers and outcome fields

blocked_features = {
    "user_id",
    "ordered",
    "action",
    "final_order",
    "final_order_flag",
    "is_synthetic",
    "data_source"
}

invalid_features = (
    set(feature_columns) & blocked_features
)

if invalid_features:
    raise ValueError(
        f"Review potentially leaking features: "
        f"{invalid_features}"
    )

if (
    set(numeric_features) |
    set(categorical_features)
) != set(feature_columns):

    raise ValueError(
        "Feature metadata is incomplete. "
        "Review numeric and categorical feature lists."
    )

if set(numeric_features) & set(categorical_features):
    raise ValueError("Overlapping feature types")

print("Feature verification: SUCCESS")

# =====================================================
# 5. PREPARE INPUT FEATURES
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

    if set(target.unique()) != {0, 1}:
        raise ValueError(
            f"{name}: Invalid target classes"
        )

y_train = y_train.astype(int)
y_validation = y_validation.astype(int)

groups = train_df["user_id"].astype(str)

print("\nTRAINING TARGET DISTRIBUTION")

print(y_train.value_counts().to_string())

print("\nVALIDATION TARGET DISTRIBUTION")

print(y_validation.value_counts().to_string())

# =====================================================
# 6. CREATE PREPROCESSING PIPELINE
# =====================================================

def create_preprocessor():

    numeric_pipeline = Pipeline([

        (
            "imputer",
            SimpleImputer(
                strategy="median",
                add_indicator=True
            )
        )

    ])

    categorical_pipeline = Pipeline([

        (
            "encoder",
            OneHotEncoder(
                handle_unknown="ignore",
                min_frequency=5
            )
        )

    ])

    return ColumnTransformer(

        transformers=[

            (
                "numeric",
                numeric_pipeline,
                numeric_features
            ),

            (
                "categorical",
                categorical_pipeline,
                categorical_features
            )

        ],

        remainder="drop"

    )

# =====================================================
# 7. CREATE USER-GROUPED CROSS VALIDATION
# =====================================================

cv = StratifiedGroupKFold(
    n_splits=N_FOLDS,
    shuffle=True,
    random_state=RANDOM_STATE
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
        raise ValueError("CV user leakage detected")

    if (
        y_train.iloc[train_index].nunique() != 2
        or y_train.iloc[val_index].nunique() != 2
    ):
        raise ValueError(
            f"Fold {fold}: Missing target class"
        )

    print(
        f"CV Fold {fold}: "
        "User overlap = 0"
    )

# =====================================================
# 8. EVALUATION FUNCTION
# =====================================================

def evaluate_model(name, model):

    positive_index = list(
        model.classes_
    ).index(1)

    scores = model.predict_proba(
        X_validation
    )[:, positive_index]

    predictions = model.predict(
        X_validation
    )

    return {

        "model": name,

        "average_precision": float(
            average_precision_score(
                y_validation,
                scores
            )
        ),

        "roc_auc": float(
            roc_auc_score(
                y_validation,
                scores
            )
        ),

        "accuracy": float(
            accuracy_score(
                y_validation,
                predictions
            )
        ),

        "balanced_accuracy": float(
            balanced_accuracy_score(
                y_validation,
                predictions
            )
        ),

        "precision": float(
            precision_score(
                y_validation,
                predictions,
                zero_division=0
            )
        ),

        "recall": float(
            recall_score(
                y_validation,
                predictions,
                zero_division=0
            )
        ),

        "f1": float(
            f1_score(
                y_validation,
                predictions,
                zero_division=0
            )
        )

    }

# =====================================================
# 9. EVALUATE ORIGINAL MODEL
# =====================================================

results = []

original_metrics = evaluate_model(
    "original_random_forest",
    original_model
)

results.append(original_metrics)

original_ap = original_metrics[
    "average_precision"
]

baseline_ap = float(
    y_validation.mean()
)

print("\nORIGINAL MODEL PERFORMANCE")

print("Validation AP:", round(original_ap, 6))
print("Constant baseline AP:", round(baseline_ap, 6))

# =====================================================
# 10. MODEL CONSTRUCTION
# =====================================================

def build_model(algorithm, params):

    if algorithm == "random_forest":

        estimator = RandomForestClassifier(

            **params,

            class_weight="balanced_subsample",
            random_state=RANDOM_STATE,
            n_jobs=N_JOBS

        )

    elif algorithm == "xgboost":

        estimator = XGBClassifier(

            **params,

            objective="binary:logistic",
            eval_metric="logloss",
            tree_method="hist",
            random_state=RANDOM_STATE,
            n_jobs=N_JOBS

        )

    elif algorithm == "lightgbm":

        estimator = LGBMClassifier(

            **params,

            objective="binary",
            random_state=RANDOM_STATE,
            n_jobs=N_JOBS,
            verbosity=-1

        )

    else:
        raise ValueError("Unknown algorithm")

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
# 11. OPTUNA PARAMETER SEARCH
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
                    "max_depth", 6, 18
                ),

            "min_samples_leaf":
                trial.suggest_int(
                    "min_samples_leaf", 5, 30
                ),

            "min_samples_split":
                trial.suggest_int(
                    "min_samples_split", 10, 50
                ),

            "max_features":
                trial.suggest_categorical(
                    "max_features",
                    ["sqrt", "log2", 0.5]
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
                    "max_depth", 3, 8
                ),

            "learning_rate":
                trial.suggest_float(
                    "learning_rate",
                    0.01, 0.2,
                    log=True
                ),

            "subsample":
                trial.suggest_float(
                    "subsample", 0.6, 1.0
                ),

            "colsample_bytree":
                trial.suggest_float(
                    "colsample_bytree",
                    0.6, 1.0
                ),

            "min_child_weight":
                trial.suggest_int(
                    "min_child_weight", 1, 20
                ),

            "reg_lambda":
                trial.suggest_float(
                    "reg_lambda",
                    0.1, 10,
                    log=True
                ),

            "scale_pos_weight":
                trial.suggest_float(
                    "scale_pos_weight",
                    1.0, 15.0
                )

        }

    else:

        params = {

            "n_estimators":
                trial.suggest_int(
                    "n_estimators",
                    100, 300,
                    step=50
                ),

            "num_leaves":
                trial.suggest_int(
                    "num_leaves", 15, 63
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
                ),

            "scale_pos_weight":
                trial.suggest_float(
                    "scale_pos_weight",
                    1.0, 15.0
                )

        }

    model = build_model(
        algorithm,
        params
    )

    scores = cross_val_score(

        model,
        X_train,
        y_train,

        cv=cv_splits,

        scoring="average_precision",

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
        f"CV AP: {mean_score:.6f}",
        flush=True
    )

    return mean_score

# =====================================================
# 12. OPTIMIZE THREE ALGORITHMS
# =====================================================

algorithms = [
    "random_forest",
    "xgboost",
    "lightgbm"
]

best_model = original_model

best_model_name = "original_random_forest"

best_validation_ap = original_ap

best_parameters = {}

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

    print("\nBest CV AP:", study.best_value)

    print("Best parameters:", study.best_params)

    study.trials_dataframe().to_csv(

        REPORT_DIR /
        f"{algorithm}_optimization_trials.csv",

        index=False

    )

    # Refit best candidate using training data only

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

    metrics["cv_average_precision"] = float(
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

    # Keep original model if candidates perform worse

    if (
        metrics["average_precision"]
        > best_validation_ap
    ):

        best_model = candidate

        best_model_name = (
            f"optimized_{algorithm}"
        )

        best_validation_ap = metrics[
            "average_precision"
        ]

        best_parameters = study.best_params

# =====================================================
# 13. FINAL MODEL COMPARISON
# =====================================================

results_df = pd.DataFrame(
    results
).sort_values(

    "average_precision",
    ascending=False

)

results_df.to_csv(

    REPORT_DIR /
    "optimization_comparison.csv",

    index=False

)

print("\nFINAL OPTIMIZATION COMPARISON")

print(
    results_df.round(6).to_string(
        index=False
    )
)

# =====================================================
# 14. CALCULATE IMPROVEMENT
# =====================================================

absolute_improvement = (
    best_validation_ap - original_ap
)

relative_improvement = (

    absolute_improvement /
    original_ap * 100

    if original_ap > 0 else 0

)

improved = bool(
    best_validation_ap > original_ap
)

# =====================================================
# 15. SAVE SELECTED MODEL
# =====================================================

model_path = (

    OUTPUT_DIR /
    "food_recommendation_model.joblib"

)

joblib.dump(

    best_model,
    model_path,
    compress=3

)

# =====================================================
# 16. SAVE OPTIMIZATION METADATA
# =====================================================

optimized_metadata = {

    **metadata,

    "model_name": best_model_name,

    "original_validation_ap":
        float(original_ap),

    "validation_average_precision":
        float(best_validation_ap),

    "baseline_average_precision":
        float(baseline_ap),

    "absolute_improvement":
        float(absolute_improvement),

    "relative_improvement_percent":
        float(relative_improvement),

    "optimization_improved":
        improved,

    "best_parameters":
        best_parameters,

    "optimization_method":
        "Optuna TPE",

    "cross_validation":
        "StratifiedGroupKFold",

    "cross_validation_folds":
        N_FOLDS,

    "trials_per_algorithm":
        N_TRIALS,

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
# 17. VERIFY SAVED MODEL
# =====================================================

loaded_model = joblib.load(
    model_path
)

sample = X_validation.head(20)

before = best_model.predict_proba(
    sample
)

after = loaded_model.predict_proba(
    sample
)

if not np.allclose(before, after):

    raise ValueError(
        "Saved model verification failed"
    )

# =====================================================
# 18. FINAL SUMMARY
# =====================================================

print("\n" + "=" * 65)
print("FINAL FOOD MODEL OPTIMIZATION SUMMARY")
print("=" * 65)

print("Original model: Random Forest")

print("Selected model:", best_model_name)

print(
    "Original validation AP:",
    round(original_ap, 6)
)

print(
    "Selected validation AP:",
    round(best_validation_ap, 6)
)

print(
    "Baseline AP:",
    round(baseline_ap, 6)
)

print(
    "Relative improvement:",
    round(relative_improvement, 2),
    "%"
)

print("Optimization improved:", improved)

print("Original model preserved: YES")

print("Saved model verification: SUCCESS")

print("Test data used for tuning: NO")

print("Fresh holdout evaluation: PENDING")

print("Clinical deployment: NOT APPROVED")

print("Model saved:", model_path)

print("Reports saved:", REPORT_DIR)

print("\n" + "=" * 65)
print("FOOD MODEL OPTIMIZATION COMPLETED")
print("=" * 65)
