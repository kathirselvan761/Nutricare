
# ================================================================
# NUTRICARE AI
# STEP 47 - EXTRACT ACTUAL FITTED MODEL PREPROCESSING
# ================================================================

import json
import hashlib
import traceback
import platform
from pathlib import Path
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import (
    StandardScaler,
    MinMaxScaler,
    RobustScaler,
    MaxAbsScaler,
    OneHotEncoder,
    OrdinalEncoder,
)


# ================================================================
# 1. PROJECT CONFIGURATION
# ================================================================

BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_DIR = BASE_DIR / "models" / "optimized"

OUTPUT_DIR = (
    BASE_DIR
    / "reports"
    / "deployment"
    / "preprocessing"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_CONFIG = {
    "food_recommendation": {
        "folder": "model1_food",
        "filename": "food_recommendation_model.joblib",
        "expected_features": 28,
        "report": "food_preprocessing.json",
    },
    "dietary_compliance": {
        "folder": "model2_compliance",
        "filename": "dietary_compliance_model.joblib",
        "expected_features": 8,
        "report": "compliance_preprocessing.json",
    },
    "health_trend": {
        "folder": "model3_health",
        "filename": "health_trend_model.joblib",
        "expected_features": 14,
        "report": "health_preprocessing.json",
    },
}


# ================================================================
# 2. JSON SERIALIZATION
# ================================================================

def make_json_safe(value):

    if value is None or value is pd.NA or value is pd.NaT:
        return None

    if isinstance(value, np.ndarray):
        return make_json_safe(value.tolist())

    if isinstance(value, np.generic):
        return make_json_safe(value.item())

    if isinstance(value, float):
        if not np.isfinite(value):
            return None
        return value

    if isinstance(value, (str, int, bool)):
        return value

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, slice):
        return {
            "start": value.start,
            "stop": value.stop,
            "step": value.step,
        }

    if isinstance(value, dict):
        return {
            str(k): make_json_safe(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple, set)):
        return [make_json_safe(v) for v in value]

    if isinstance(value, (pd.Series, pd.Index)):
        return make_json_safe(value.tolist())

    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    return repr(value)


def save_json(data, filename):

    output_path = OUTPUT_DIR / filename

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            make_json_safe(data),
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )

    print(f"Report saved: {output_path}")

    return output_path


# ================================================================
# 3. FILE INTEGRITY
# ================================================================

def calculate_sha256(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            sha256.update(block)

    return sha256.hexdigest()


# ================================================================
# 4. EXTRACT MODEL INPUT FEATURES
# ================================================================

def extract_input_features(model):

    if hasattr(model, "feature_names_in_"):

        return [
            str(name)
            for name in model.feature_names_in_
        ]

    if isinstance(model, Pipeline):

        for _, step in model.steps:

            if hasattr(step, "feature_names_in_"):

                return [
                    str(name)
                    for name in step.feature_names_in_
                ]

    return []


def get_output_features(transformer, input_features):

    if not hasattr(transformer, "get_feature_names_out"):
        return None

    try:

        if input_features is not None:
            names = transformer.get_feature_names_out(
                input_features
            )
        else:
            names = transformer.get_feature_names_out()

        return [str(name) for name in names]

    except Exception:

        try:
            return [
                str(name)
                for name in transformer.get_feature_names_out()
            ]

        except Exception:
            return None


# ================================================================
# 5. RESOLVE COLUMN TRANSFORMER SELECTORS
# ================================================================

def resolve_columns(columns, all_features):

    if isinstance(columns, str):
        return [columns]

    if isinstance(columns, (int, np.integer)):

        if all_features is not None:
            return [all_features[int(columns)]]

        return [int(columns)]

    if isinstance(columns, slice):

        if all_features is not None:
            return list(all_features[columns])

        return make_json_safe(columns)

    if isinstance(
        columns,
        (list, tuple, np.ndarray, pd.Index),
    ):

        columns = list(columns)

        if not columns:
            return []

        if all(
            isinstance(c, (bool, np.bool_))
            for c in columns
        ):

            if (
                all_features is not None
                and len(columns) == len(all_features)
            ):
                return [
                    feature
                    for feature, selected
                    in zip(all_features, columns)
                    if selected
                ]

            return make_json_safe(columns)

        if all(
            isinstance(c, (int, np.integer))
            for c in columns
        ):

            if all_features is not None:
                return [
                    all_features[int(c)]
                    for c in columns
                ]

        return make_json_safe(columns)

    return make_json_safe(columns)


# ================================================================
# 6. MAP FITTED VALUES TO FEATURE NAMES
# ================================================================

def map_feature_values(features, values):

    if features is None or values is None:
        return None

    try:

        values = list(values)

        if len(features) != len(values):
            return None

        return {
            str(feature): make_json_safe(value)
            for feature, value
            in zip(features, values)
        }

    except Exception:
        return None


# ================================================================
# 7. EXTRACT FITTED TRANSFORMER INFORMATION
# ================================================================

def inspect_transformer(
    transformer,
    input_features=None,
    path="pipeline",
):

    if isinstance(transformer, str):

        return {
            "path": path,
            "type": transformer,
            "input_features": input_features,
            "output_features": (
                input_features
                if transformer == "passthrough"
                else []
            ),
        }

    result = {
        "path": path,
        "type": type(transformer).__name__,
        "module": type(transformer).__module__,
        "input_features": input_features,
        "parameters": {},
        "fitted_attributes": {},
    }

    if hasattr(transformer, "get_params"):

        result["parameters"] = make_json_safe(
            transformer.get_params(deep=False)
        )

    if hasattr(transformer, "n_features_in_"):

        result["n_features_in"] = int(
            transformer.n_features_in_
        )

    if hasattr(transformer, "feature_names_in_"):

        result["fitted_feature_names"] = [
            str(name)
            for name in transformer.feature_names_in_
        ]

    # ------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------

    if isinstance(transformer, Pipeline):

        result["steps"] = []

        current_features = input_features

        for step_name, step in transformer.steps:

            step_result = inspect_transformer(
                step,
                current_features,
                path=f"{path}.{step_name}",
            )

            result["steps"].append({
                "step_name": step_name,
                "details": step_result,
            })

            current_features = step_result.get(
                "output_features"
            )

        result["output_features"] = get_output_features(
            transformer,
            input_features,
        )

        return result

    # ------------------------------------------------------------
    # ColumnTransformer
    # ------------------------------------------------------------

    if isinstance(transformer, ColumnTransformer):

        result["remainder"] = make_json_safe(
            transformer.remainder
        )

        result["sparse_output"] = make_json_safe(
            getattr(transformer, "sparse_output_", None)
        )

        result["transformers"] = []

        for name, fitted_transformer, columns in (
            transformer.transformers_
        ):

            selected_features = resolve_columns(
                columns,
                input_features,
            )

            branch_result = inspect_transformer(
                fitted_transformer,
                selected_features,
                path=f"{path}.{name}",
            )

            result["transformers"].append({
                "transformer_name": name,
                "selected_features": selected_features,
                "details": branch_result,
            })

        result["output_indices"] = make_json_safe(
            getattr(transformer, "output_indices_", {})
        )

        result["output_features"] = get_output_features(
            transformer,
            input_features,
        )

        return result

    # ------------------------------------------------------------
    # SimpleImputer
    # ------------------------------------------------------------

    if isinstance(transformer, SimpleImputer):

        statistics = getattr(
            transformer,
            "statistics_",
            None,
        )

        result["imputation"] = {
            "strategy": make_json_safe(
                transformer.strategy
            ),
            "missing_values": repr(
                transformer.missing_values
            ),
            "fill_value": make_json_safe(
                transformer.fill_value
            ),
            "add_indicator": transformer.add_indicator,
            "keep_empty_features": getattr(
                transformer,
                "keep_empty_features",
                None,
            ),
            "statistics": make_json_safe(statistics),
            "statistics_by_feature": map_feature_values(
                input_features,
                statistics,
            ),
        }

    # ------------------------------------------------------------
    # StandardScaler
    # ------------------------------------------------------------

    elif isinstance(transformer, StandardScaler):

        result["scaling"] = {
            "scaler": "StandardScaler",
            "with_mean": transformer.with_mean,
            "with_std": transformer.with_std,
            "mean": make_json_safe(
                getattr(transformer, "mean_", None)
            ),
            "variance": make_json_safe(
                getattr(transformer, "var_", None)
            ),
            "scale": make_json_safe(
                getattr(transformer, "scale_", None)
            ),
            "mean_by_feature": map_feature_values(
                input_features,
                getattr(transformer, "mean_", None),
            ),
            "scale_by_feature": map_feature_values(
                input_features,
                getattr(transformer, "scale_", None),
            ),
            "formula": (
                "Subtract fitted mean if with_mean=True; "
                "divide by fitted scale if with_std=True."
            ),
        }

    # ------------------------------------------------------------
    # MinMaxScaler
    # ------------------------------------------------------------

    elif isinstance(transformer, MinMaxScaler):

        result["scaling"] = {
            "scaler": "MinMaxScaler",
            "feature_range": transformer.feature_range,
            "clip": transformer.clip,
            "data_min": make_json_safe(
                getattr(transformer, "data_min_", None)
            ),
            "data_max": make_json_safe(
                getattr(transformer, "data_max_", None)
            ),
            "data_range": make_json_safe(
                getattr(transformer, "data_range_", None)
            ),
            "scale": make_json_safe(
                getattr(transformer, "scale_", None)
            ),
            "min_offset": make_json_safe(
                getattr(transformer, "min_", None)
            ),
            "formula": (
                "x_scaled = x * scale_ + min_; "
                "clip to feature_range if clip=True."
            ),
        }

    # ------------------------------------------------------------
    # RobustScaler
    # ------------------------------------------------------------

    elif isinstance(transformer, RobustScaler):

        result["scaling"] = {
            "scaler": "RobustScaler",
            "quantile_range": transformer.quantile_range,
            "with_centering": transformer.with_centering,
            "with_scaling": transformer.with_scaling,
            "unit_variance": transformer.unit_variance,
            "center": make_json_safe(
                getattr(transformer, "center_", None)
            ),
            "scale": make_json_safe(
                getattr(transformer, "scale_", None)
            ),
            "formula": (
                "Subtract fitted center if enabled; "
                "divide by fitted scale if enabled."
            ),
        }

    # ------------------------------------------------------------
    # MaxAbsScaler
    # ------------------------------------------------------------

    elif isinstance(transformer, MaxAbsScaler):

        result["scaling"] = {
            "scaler": "MaxAbsScaler",
            "max_abs": make_json_safe(
                getattr(transformer, "max_abs_", None)
            ),
            "scale": make_json_safe(
                getattr(transformer, "scale_", None)
            ),
            "formula": "x_scaled = x / scale_",
        }

    # ------------------------------------------------------------
    # OneHotEncoder
    # ------------------------------------------------------------

    elif isinstance(transformer, OneHotEncoder):

        categories = getattr(
            transformer,
            "categories_",
            None,
        )

        result["encoding"] = {
            "encoder": "OneHotEncoder",
            "handle_unknown": transformer.handle_unknown,
            "drop": make_json_safe(transformer.drop),
            "drop_idx": make_json_safe(
                getattr(transformer, "drop_idx_", None)
            ),
            "min_frequency": make_json_safe(
                getattr(transformer, "min_frequency", None)
            ),
            "max_categories": make_json_safe(
                getattr(transformer, "max_categories", None)
            ),
            "categories": make_json_safe(categories),
            "categories_by_feature": map_feature_values(
                input_features,
                categories,
            ),
        }

    # ------------------------------------------------------------
    # OrdinalEncoder
    # ------------------------------------------------------------

    elif isinstance(transformer, OrdinalEncoder):

        categories = getattr(
            transformer,
            "categories_",
            None,
        )

        result["encoding"] = {
            "encoder": "OrdinalEncoder",
            "handle_unknown": transformer.handle_unknown,
            "unknown_value": make_json_safe(
                transformer.unknown_value
            ),
            "encoded_missing_value": make_json_safe(
                transformer.encoded_missing_value
            ),
            "categories": make_json_safe(categories),
            "categories_by_feature": map_feature_values(
                input_features,
                categories,
            ),
        }

    # ------------------------------------------------------------
    # Generic fitted attributes
    # ------------------------------------------------------------

    attributes = [
        "statistics_",
        "mean_",
        "var_",
        "scale_",
        "center_",
        "min_",
        "max_abs_",
        "data_min_",
        "data_max_",
        "data_range_",
        "categories_",
        "classes_",
        "drop_idx_",
        "infrequent_categories_",
        "n_samples_seen_",
        "n_features_in_",
        "feature_names_in_",
        "quantiles_",
        "references_",
        "lambdas_",
        "bin_edges_",
        "n_bins_",
    ]

    for attribute in attributes:

        try:

            if hasattr(transformer, attribute):

                result["fitted_attributes"][attribute] = (
                    make_json_safe(
                        getattr(transformer, attribute)
                    )
                )

        except Exception as error:

            result["fitted_attributes"][attribute] = {
                "extraction_error": str(error)
            }

    result["output_features"] = get_output_features(
        transformer,
        input_features,
    )

    return result


# ================================================================
# 8. COLLECT PREPROCESSING OPERATIONS
# ================================================================

def collect_operations(node, operations=None):

    if operations is None:
        operations = {
            "imputers": [],
            "scalers": [],
            "encoders": [],
            "other_transformers": [],
        }

    if "imputation" in node:

        operations["imputers"].append({
            "path": node["path"],
            "features": node["input_features"],
            **node["imputation"],
        })

    elif "scaling" in node:

        operations["scalers"].append({
            "path": node["path"],
            "features": node["input_features"],
            **node["scaling"],
        })

    elif "encoding" in node:

        operations["encoders"].append({
            "path": node["path"],
            "features": node["input_features"],
            **node["encoding"],
        })

    elif node.get("type") not in (
        "Pipeline",
        "ColumnTransformer",
        "passthrough",
        "drop",
    ):

        operations["other_transformers"].append({
            "path": node.get("path"),
            "type": node.get("type"),
            "features": node.get("input_features"),
        })

    for step in node.get("steps", []):

        collect_operations(
            step["details"],
            operations,
        )

    for branch in node.get("transformers", []):

        collect_operations(
            branch["details"],
            operations,
        )

    return operations


# ================================================================
# 9. EXTRACT FINAL ESTIMATOR
# ================================================================

def extract_final_estimator(model):

    estimator = model

    while isinstance(estimator, Pipeline):

        estimator = estimator.steps[-1][1]

    information = {
        "estimator_type": type(estimator).__name__,
        "estimator_module": type(estimator).__module__,
        "supports_predict": hasattr(estimator, "predict"),
        "supports_predict_proba": hasattr(
            estimator,
            "predict_proba",
        ),
        "classes": make_json_safe(
            getattr(estimator, "classes_", None)
        ),
        "parameters": {},
        "class_label_meanings": "NOT_VERIFIED",
    }

    if hasattr(estimator, "get_params"):

        information["parameters"] = make_json_safe(
            estimator.get_params(deep=False)
        )

    return information


# ================================================================
# 10. INSPECT INDIVIDUAL MODEL
# ================================================================

def inspect_model(model_name, config):

    print("\n" + "=" * 65)
    print(f"MODEL: {model_name.upper()}")
    print("=" * 65)

    model_path = (
        MODEL_DIR
        / config["folder"]
        / config["filename"]
    )

    metadata_path = (
        MODEL_DIR
        / config["folder"]
        / "model_metadata.json"
    )

    if not model_path.is_file():

        raise FileNotFoundError(
            f"Model file not found: {model_path}"
        )

    original_hash = calculate_sha256(model_path)

    # Load trusted local training artifacts only.
    model = joblib.load(model_path)

    print("Model loading: SUCCESS")
    print(f"Model type: {type(model).__name__}")

    input_features = extract_input_features(model)

    expected_features = config["expected_features"]
    actual_features = len(input_features)

    print(f"Expected features: {expected_features}")
    print(f"Actual features: {actual_features}")

    if actual_features != expected_features:

        raise ValueError(
            f"Feature count mismatch: "
            f"expected {expected_features}, "
            f"found {actual_features}"
        )

    if len(set(input_features)) != actual_features:

        raise ValueError("Duplicate input feature names")

    metadata = {}

    if metadata_path.is_file():

        with open(
            metadata_path,
            "r",
            encoding="utf-8",
        ) as file:

            metadata = json.load(file)

    # Inspect preprocessing separately from final estimator.
    preprocessing_nodes = []

    current_features = input_features

    if isinstance(model, Pipeline):

        for step_name, step in model.steps[:-1]:

            node = inspect_transformer(
                step,
                current_features,
                path=f"pipeline.{step_name}",
            )

            preprocessing_nodes.append(node)

            current_features = node.get(
                "output_features"
            )

    operations = {
        "imputers": [],
        "scalers": [],
        "encoders": [],
        "other_transformers": [],
    }

    for node in preprocessing_nodes:

        collect_operations(node, operations)

    estimator_info = extract_final_estimator(model)

    final_hash = calculate_sha256(model_path)

    integrity_passed = original_hash == final_hash

    if not integrity_passed:

        raise RuntimeError(
            "Model file integrity verification failed"
        )

    # ------------------------------------------------------------
    # Display actual extracted operations
    # ------------------------------------------------------------

    print("\nPREPROCESSING OPERATIONS")
    print("-" * 65)

    print(
        f"Imputers: {len(operations['imputers'])}"
    )

    for imputer in operations["imputers"]:

        print(f"  Path: {imputer['path']}")
        print(f"  Strategy: {imputer['strategy']}")
        print(f"  Features: {imputer['features']}")

    print(
        f"\nScalers: {len(operations['scalers'])}"
    )

    for scaler in operations["scalers"]:

        print(f"  Scaler: {scaler['scaler']}")
        print(f"  Features: {scaler['features']}")

    print(
        f"\nEncoders: {len(operations['encoders'])}"
    )

    for encoder in operations["encoders"]:

        print(f"  Encoder: {encoder['encoder']}")
        print(f"  Features: {encoder['features']}")

    print("\nFINAL ESTIMATOR")
    print("-" * 65)

    print(
        f"Estimator: "
        f"{estimator_info['estimator_type']}"
    )

    print(
        f"Classes: {estimator_info['classes']}"
    )

    print(
        "Predict probability supported: "
        f"{estimator_info['supports_predict_proba']}"
    )

    print("Model file integrity: PASS")

    # ------------------------------------------------------------
    # Build detailed report
    # ------------------------------------------------------------

    report = {
        "project": "NutriCare AI",
        "step": 47,
        "model_name": model_name,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "SUCCESS",
        "model_file": str(
            model_path.relative_to(BASE_DIR)
        ),
        "model_type": type(model).__name__,
        "expected_feature_count": expected_features,
        "actual_feature_count": actual_features,
        "input_features": input_features,
        "embedded_preprocessing_detected": bool(
            preprocessing_nodes
        ),
        "pipeline_step_names": (
            [name for name, _ in model.steps]
            if isinstance(model, Pipeline)
            else []
        ),
        "preprocessing_operations": operations,
        "preprocessing_structure": preprocessing_nodes,
        "final_estimator": estimator_info,
        "training_metadata": metadata,
        "file_integrity": {
            "sha256_before": original_hash,
            "sha256_after": final_hash,
            "unchanged": integrity_passed,
        },
        "integration_guidance": {
            "use_saved_pipeline_for_prediction": True,
            "repeat_embedded_preprocessing": False,
            "preserve_original_feature_names": True,
            "preserve_expected_feature_types": True,
            "external_feature_engineering_verified": False,
            "numeric_units_verified": False,
            "acceptable_numeric_ranges_verified": False,
            "historical_formulas_verified": False,
            "target_leakage_verified": False,
            "output_label_meanings_verified": False,
        },
        "limitations": [
            "Only saved fitted model artifacts were inspected.",
            "External training transformations require source-code review.",
            "Imputer statistics are not acceptable input ranges.",
            "Encoder categories are not clinical eligibility rules.",
            "Class identifiers do not establish class meanings.",
            "Unknown transformers require manual review.",
        ],
        "model_retraining": False,
        "prediction_test_performed": False,
        "patient_data_used": False,
        "clinical_use_allowed": False,
    }

    save_json(report, config["report"])

    return report


# ================================================================
# 11. MAIN EXECUTION
# ================================================================

def main():

    print("=" * 65)
    print("NUTRICARE AI - STEP 47")
    print("ACTUAL FITTED MODEL PREPROCESSING EXTRACTION")
    print("=" * 65)

    print(f"Project directory: {BASE_DIR}")
    print(f"Model directory: {MODEL_DIR}")
    print(f"Output directory: {OUTPUT_DIR}")

    print("\nENVIRONMENT")
    print("-" * 65)

    environment = {
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "joblib": joblib.__version__,
    }

    for name, version in environment.items():

        print(f"{name}: {version}")

    results = {}

    passed_models = 0
    failed_models = 0
    total_features = 0

    for model_name, config in MODEL_CONFIG.items():

        try:

            report = inspect_model(
                model_name,
                config,
            )

            operations = report[
                "preprocessing_operations"
            ]

            results[model_name] = {
                "status": "SUCCESS",
                "feature_count": report[
                    "actual_feature_count"
                ],
                "estimator": report[
                    "final_estimator"
                ]["estimator_type"],
                "embedded_preprocessing_detected": report[
                    "embedded_preprocessing_detected"
                ],
                "imputer_count": len(
                    operations["imputers"]
                ),
                "scaler_count": len(
                    operations["scalers"]
                ),
                "encoder_count": len(
                    operations["encoders"]
                ),
                "other_transformer_count": len(
                    operations["other_transformers"]
                ),
                "model_file_unchanged": True,
                "report": config["report"],
            }

            passed_models += 1

            total_features += report[
                "actual_feature_count"
            ]

        except Exception as error:

            failed_models += 1

            results[model_name] = {
                "status": "FAILED",
                "error": str(error),
            }

            print(f"\nERROR: {error}")

            traceback.print_exc()

    overall_success = (
        passed_models == 3
        and failed_models == 0
        and total_features == 50
    )

    summary = {
        "project": "NutriCare AI",
        "step": 47,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "environment": environment,
        "total_models": len(MODEL_CONFIG),
        "models_passed": passed_models,
        "models_failed": failed_models,
        "total_input_features": total_features,
        "expected_total_input_features": 50,
        "model_results": results,
        "model_retraining": False,
        "prediction_test_performed": False,
        "patient_data_used": False,
        "clinical_use_allowed": False,
        "preprocessing_extraction_status": (
            "SUCCESS"
            if overall_success
            else "FAILED"
        ),
        "external_feature_engineering_status": "PENDING",
        "numeric_feature_statistics_status": "PENDING",
        "output_label_verification_status": "PENDING",
        "health_target_leakage_audit_status": "PENDING",
        "clinical_validation_status": "PENDING",
    }

    print("\n" + "=" * 65)
    print("FINAL PREPROCESSING EXTRACTION SUMMARY")
    print("=" * 65)

    print(f"Total models: {len(MODEL_CONFIG)}")
    print(f"Models passed: {passed_models}")
    print(f"Models failed: {failed_models}")
    print(f"Total input features: {total_features}")

    for model_name, result in results.items():

        print(f"\n{model_name.upper()}")
        print(f"Status: {result['status']}")

        if result["status"] == "SUCCESS":

            print(
                f"Imputers: {result['imputer_count']}"
            )

            print(
                f"Scalers: {result['scaler_count']}"
            )

            print(
                f"Encoders: {result['encoder_count']}"
            )

            print(
                "Other transformers: "
                f"{result['other_transformer_count']}"
            )

    print("\nModel retraining: False")
    print("Prediction test performed: False")
    print("Patient data used: False")
    print("Clinical use allowed: False")

    save_json(
        summary,
        "preprocessing_summary.json",
    )

    print("\n" + "=" * 65)

    if overall_success:

        print(
            "STEP 47 COMPLETED SUCCESSFULLY"
        )

        print(
            "NEXT STEP: NUMERIC FEATURE STATISTICS"
        )

    else:

        print(
            "STEP 47 FAILED - REVIEW ERRORS"
        )

    print("=" * 65)

    if not overall_success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
