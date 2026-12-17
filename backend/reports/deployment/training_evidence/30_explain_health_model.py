
from pathlib import Path
import hashlib
import json

import joblib
import numpy as np
import pandas as pd
import shap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# =====================================================
# NUTRICARE AI
# STEP 12.4 - HEALTH TREND MODEL SHAP EXPLAINABILITY
# =====================================================


# =====================================================
# 1. PROJECT CONFIGURATION
# =====================================================

BASE = Path(__file__).resolve().parent.parent

MODEL = (
    BASE
    / "models"
    / "optimized"
    / "model3_health"
    / "health_trend_model.joblib"
)

META = MODEL.parent / "model_metadata.json"

DATA = (
    BASE
    / "data"
    / "splits"
    / "model3_health"
)

OUT = (
    BASE
    / "reports"
    / "xai"
    / "model3_health"
)

OUT.mkdir(parents=True, exist_ok=True)

SEED = 42

BACKGROUND_SIZE = 50
EXPLANATION_SIZE = 100
PERMUTATIONS = 10

STRICT = 1e-5
TOLERANCE = 1e-3

TARGET = "next_quarter_health_trend"

EXPECTED_CLASSES = {
    "improving",
    "stable",
    "declining"
}


# =====================================================
# 2. HELPER FUNCTIONS
# =====================================================

def save_json(name, obj):

    (OUT / name).write_text(
        json.dumps(
            obj,
            indent=2,
            allow_nan=False
        ),
        encoding="utf-8"
    )


def digest(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def find_list(metadata, keys):

    for key in keys:

        value = metadata.get(key)

        if isinstance(value, list) and value:

            return value

    return None


# =====================================================
# 3. MAIN FUNCTION
# =====================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - HEALTH TREND MODEL EXPLAINABILITY"
    )

    print("=" * 70)

    # =================================================
    # 4. VERIFY REQUIRED FILES
    # =================================================

    required_files = [
        MODEL,
        META,
        DATA / "train.csv",
        DATA / "validation.csv"
    ]

    for path in required_files:

        if not path.is_file():

            raise FileNotFoundError(path)

    print("\nRequired files: SUCCESS")

    # =================================================
    # 5. LOAD OPTIMIZED MODEL
    # =================================================

    original_hash = digest(MODEL)

    # Load trusted locally trained models only.

    model = joblib.load(MODEL)

    metadata = json.loads(
        META.read_text(encoding="utf-8")
    )

    if not callable(
        getattr(model, "predict_proba", None)
    ):

        raise TypeError(
            "Model does not support predict_proba()"
        )

    print("\nMODEL INFORMATION")

    print("Model type:", type(model).__name__)

    print("Model loading: SUCCESS")

    # =================================================
    # 6. IDENTIFY MODEL FEATURES
    # =================================================

    features = find_list(
        metadata,
        [
            "feature_columns",
            "input_features",
            "features",
            "feature_names"
        ]
    )

    fitted_names = getattr(
        model,
        "feature_names_in_",
        None
    )

    if features is None and fitted_names is not None:

        features = list(fitted_names)

    if (
        features is None
        or len(features) != 14
        or len(set(features)) != 14
    ):

        raise ValueError(
            f"Invalid model feature metadata: {features}"
        )

    if fitted_names is not None:

        if list(fitted_names) != features:

            raise ValueError(
                "Model feature order mismatch"
            )

    if TARGET in features or "user_id" in features:

        raise ValueError(
            "Target or user ID found in input features"
        )

    print("Total input features:", len(features))

    # =================================================
    # 7. LOAD TRAINING AND VALIDATION DATA
    # =================================================

    required_columns = features + [
        "user_id",
        TARGET
    ]

    train = pd.read_csv(
        DATA / "train.csv",
        usecols=required_columns,
        dtype={"user_id": "string"}
    )

    val = pd.read_csv(
        DATA / "validation.csv",
        usecols=required_columns,
        dtype={"user_id": "string"}
    )

    for frame in (train, val):

        if (
            frame.empty
            or frame.user_id.isna().any()
            or frame.user_id.str.strip().eq("").any()
        ):

            raise ValueError(
                "Empty dataset or missing user IDs"
            )

    overlap = (
        set(train.user_id)
        & set(val.user_id)
    )

    if overlap:

        raise ValueError(
            f"Train-validation user overlap: {len(overlap)}"
        )

    print("\nDATASET INFORMATION")

    print("Training rows:", len(train))

    print("Validation rows:", len(val))

    print("Training users:", train.user_id.nunique())

    print("Validation users:", val.user_id.nunique())

    print("User overlap: 0")

    print("Test data used: NO")

    # =================================================
    # 8. IDENTIFY NUMERIC AND CATEGORICAL FEATURES
    # =================================================

    numeric_features = find_list(
        metadata,
        [
            "numeric_features",
            "numerical_features",
            "numeric_columns",
            "numerical_columns"
        ]
    )

    categorical_features = find_list(
        metadata,
        [
            "categorical_features",
            "categorical_columns",
            "category_columns"
        ]
    )

    if numeric_features is None:

        numeric_features = [
            col for col in features
            if pd.api.types.is_numeric_dtype(train[col])
        ]

    if categorical_features is None:

        categorical_features = [
            col for col in features
            if col not in numeric_features
        ]

    if (
        len(numeric_features) != 13
        or len(categorical_features) != 1
        or set(numeric_features)
        & set(categorical_features)
        or (
            set(numeric_features)
            | set(categorical_features)
        ) != set(features)
    ):

        raise ValueError(
            "Unexpected feature types. "
            f"Numeric: {numeric_features}; "
            f"Categorical: {categorical_features}"
        )

    print("\nFEATURE INFORMATION")

    print("Numeric features:", len(numeric_features))

    print(
        "Categorical features:",
        len(categorical_features)
    )

    print("Feature verification: SUCCESS")

    for i, feature in enumerate(features, start=1):

        feature_type = (
            "numeric"
            if feature in numeric_features
            else "categorical"
        )

        print(f"{i}. {feature} [{feature_type}]")

    # =================================================
    # 9. VERIFY MODEL CLASS LABELS
    # =================================================

    raw_classes = getattr(
        model,
        "classes_",
        None
    )

    if raw_classes is None:

        raise ValueError(
            "Model class labels unavailable"
        )

    raw_classes = list(raw_classes)

    if len(raw_classes) != 3:

        raise ValueError(
            f"Expected three classes: {raw_classes}"
        )

    classes = [
        str(value).strip().lower()
        for value in raw_classes
    ]

    # Resolve encoded class labels using explicit metadata.
    # Never guess the class order.

    if set(classes) != EXPECTED_CLASSES:

        resolved = None

        for key in [
            "id_to_label",
            "class_mapping",
            "label_mapping",
            "class_to_label",
            "label_to_id",
            "label_to_class"
        ]:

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

                labels = [
                    candidate.get(str(value))
                    for value in raw_classes
                ]

                if set(labels) == EXPECTED_CLASSES:

                    resolved = labels

                    break

            if resolved is not None:

                break

        if resolved is None:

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

                    labels = [
                        str(names[index]).strip().lower()
                        for index in indices
                    ]

                except (ValueError, IndexError, TypeError):

                    continue

                if set(labels) == EXPECTED_CLASSES:

                    resolved = labels

                    break

        if resolved is None:

            raise ValueError(
                "Cannot verify encoded class mapping. "
                f"Model classes: {raw_classes}. "
                "Inspect model_metadata.json."
            )

        classes = resolved

    print("\nMODEL CLASSES")

    for i, label in enumerate(classes):

        print(f"Probability column {i}: {label}")

    print("Class mapping verification: SUCCESS")

    # =================================================
    # 10. PREPARE ORIGINAL INPUT DATA
    # =================================================

    def prepare(frame):

        result = frame[features].copy()

        for col in numeric_features:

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

        for col in categorical_features:

            result[col] = result[col].astype(object)

            result[col] = result[col].where(
                result[col].notna(),
                np.nan
            )

        return result

    background = prepare(
        train.sample(
            min(BACKGROUND_SIZE, len(train)),
            random_state=SEED
        )
    ).reset_index(drop=True)

    # Sample across target classes where available.

    sample_parts = []

    target_groups = val.groupby(
        TARGET,
        dropna=False
    )

    per_class = max(
        1,
        EXPLANATION_SIZE // len(classes)
    )

    for _, group in target_groups:

        sample_parts.append(
            group.sample(
                min(per_class, len(group)),
                random_state=SEED
            )
        )

    sample = pd.concat(sample_parts)

    if len(sample) < EXPLANATION_SIZE:

        remaining = val.drop(
            index=sample.index
        )

        needed = min(
            EXPLANATION_SIZE - len(sample),
            len(remaining)
        )

        if needed > 0:

            sample = pd.concat([
                sample,
                remaining.sample(
                    needed,
                    random_state=SEED
                )
            ])

    if len(sample) > EXPLANATION_SIZE:

        sample = sample.sample(
            EXPLANATION_SIZE,
            random_state=SEED
        )

    sample = sample.sample(
        frac=1,
        random_state=SEED
    ).reset_index(drop=True)

    X = prepare(sample)

    print("\nSHAP SAMPLE INFORMATION")

    print("Background rows:", len(background))

    print("Explanation rows:", len(X))

    print("\nEXPLANATION TARGET DISTRIBUTION")

    print(sample[TARGET].value_counts(dropna=False))

    # =================================================
    # 11. REVERSIBLE CATEGORICAL ENCODING
    # =================================================

    # Numeric codes are used only for SHAP masking.
    # The original categories are restored before prediction.

    category_maps = {}
    reverse_maps = {}

    for col in categorical_features:

        combined = pd.concat([
            background[col],
            X[col]
        ])

        unique_values = list(
            pd.unique(combined.dropna())
        )

        category_maps[col] = {
            value: index
            for index, value in enumerate(unique_values)
        }

        reverse_maps[col] = {
            index: value
            for value, index in category_maps[col].items()
        }

    def encode(frame):

        result = frame.copy()

        for col in categorical_features:

            mapped = result[col].map(
                category_maps[col]
            )

            unknown = (
                result[col].notna()
                & mapped.isna()
            )

            if unknown.any():

                raise ValueError(
                    f"Unknown category in {col}"
                )

            result[col] = mapped.fillna(-1)

        return result[features].to_numpy(
            dtype=np.float64
        )

    def decode(values):

        frame = pd.DataFrame(
            np.asarray(
                values,
                dtype=np.float64
            ).reshape(
                -1,
                len(features)
            ),
            columns=features
        )

        for col in categorical_features:

            decoded = []

            for value in frame[col]:

                if np.isnan(value) or value == -1:

                    decoded.append(np.nan)

                    continue

                code = int(value)

                if (
                    value != code
                    or code not in reverse_maps[col]
                ):

                    raise ValueError(
                        f"Invalid category code: {col}={value}"
                    )

                decoded.append(
                    reverse_maps[col][code]
                )

            frame[col] = pd.Series(
                decoded,
                dtype=object
            )

        return frame[features]

    background_encoded = encode(background)

    X_encoded = encode(X)

    print("\nCategorical encoding: SUCCESS")

    # =================================================
    # 12. MULTICLASS PREDICTION WRAPPER
    # =================================================

    def predict(values):

        frame = decode(values)

        probabilities = np.asarray(
            model.predict_proba(frame),
            dtype=np.float64
        )

        if probabilities.shape != (
            len(frame),
            len(classes)
        ):

            raise ValueError(
                "Unexpected probability output shape"
            )

        if not np.isfinite(probabilities).all():

            raise ValueError(
                "Nonfinite probabilities"
            )

        if (
            (probabilities < -1e-6).any()
            or (probabilities > 1 + 1e-6).any()
        ):

            raise ValueError(
                "Probability outside valid range"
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

        return probabilities

    direct = np.asarray(
        model.predict_proba(X),
        dtype=np.float64
    )

    wrapped = predict(X_encoded)

    if (
        direct.shape != wrapped.shape
        or not np.allclose(
            direct,
            wrapped,
            atol=1e-8,
            rtol=1e-6
        )
    ):

        raise ValueError(
            "Prediction wrapper mismatch"
        )

    background_direct = np.asarray(
        model.predict_proba(background),
        dtype=np.float64
    )

    if not np.allclose(
        background_direct,
        predict(background_encoded),
        atol=1e-8,
        rtol=1e-6
    ):

        raise ValueError(
            "Background prediction wrapper mismatch"
        )

    print("Prediction wrapper verification: SUCCESS")

    # =================================================
    # 13. GENERATE MULTICLASS SHAP EXPLANATIONS
    # =================================================

    print("\nGENERATING SHAP EXPLANATIONS...")

    print("Method: Permutation SHAP")

    print("Output: Class probabilities")

    print("SHAP permutations:", PERMUTATIONS)

    masker = shap.maskers.Independent(
        background_encoded,
        max_samples=BACKGROUND_SIZE
    )

    explainer = shap.PermutationExplainer(
        predict,
        masker,
        feature_names=features,
        seed=SEED
    )

    max_evaluations = PERMUTATIONS * (
        2 * len(features) + 1
    )

    explanation = explainer(
        X_encoded,
        max_evals=max_evaluations
    )

    values = np.asarray(
        explanation.values,
        dtype=np.float64
    )

    bases = np.asarray(
        explanation.base_values,
        dtype=np.float64
    )

    if bases.shape == (len(classes),):

        bases = np.tile(
            bases,
            (len(X), 1)
        )

    expected_shape = (
        len(X),
        len(features),
        len(classes)
    )

    if values.shape != expected_shape:

        raise ValueError(
            f"Unexpected SHAP shape: {values.shape}; "
            f"Expected: {expected_shape}"
        )

    if bases.shape != (
        len(X),
        len(classes)
    ):

        raise ValueError(
            f"Unexpected base value shape: {bases.shape}"
        )

    if (
        not np.isfinite(values).all()
        or not np.isfinite(bases).all()
    ):

        raise ValueError(
            "Nonfinite SHAP output"
        )

    print("SHAP shape:", values.shape)

    print("SHAP generation: SUCCESS")

    # =================================================
    # 14. MULTICLASS ADDITIVITY VERIFICATION
    # =================================================

    reconstructed = (
        bases + values.sum(axis=1)
    )

    errors = np.abs(
        reconstructed - direct
    )

    max_error = float(errors.max())

    mean_error = float(errors.mean())

    repeat_error = float(
        np.max(
            np.abs(
                predict(X_encoded) - direct
            )
        )
    )

    strict_rows = (
        errors <= STRICT
    ).all(axis=1)

    tolerance_rows = (
        errors <= TOLERANCE
    ).all(axis=1)

    if max_error <= STRICT:

        status = "STRICT_PASS"

    elif max_error <= TOLERANCE:

        status = "PASS_WITH_TOLERANCE"

    else:

        status = "FAILED"

    if repeat_error > 1e-6:

        status = "FAILED"

    print("\nSHAP VERIFICATION")

    print("Maximum additivity error:", max_error)

    print("Mean additivity error:", mean_error)

    print("Prediction consistency error:", repeat_error)

    print(
        "Strictly passing rows:",
        int(strict_rows.sum()),
        "/",
        len(X)
    )

    print(
        "Tolerance passing rows:",
        int(tolerance_rows.sum()),
        "/",
        len(X)
    )

    print("SHAP additivity verification:", status)

    # =================================================
    # 15. SAVE ADDITIVITY REPORT
    # =================================================

    check = pd.DataFrame({

        "user_id": sample.user_id,

        "actual_target": sample[TARGET],

        "strict_pass": strict_rows,

        "tolerance_pass": tolerance_rows,

        "maximum_row_error": errors.max(axis=1)
    })

    for index, label in enumerate(classes):

        check[f"probability_{label}"] = (
            direct[:, index]
        )

        check[f"reconstructed_{label}"] = (
            reconstructed[:, index]
        )

        check[f"error_{label}"] = (
            errors[:, index]
        )

    check.to_csv(
        OUT / "health_shap_additivity_check.csv",
        index=False
    )

    class_verification = {}

    for index, label in enumerate(classes):

        class_verification[label] = {

            "maximum_error": float(
                errors[:, index].max()
            ),

            "mean_error": float(
                errors[:, index].mean()
            ),

            "strict_pass_count": int(
                (errors[:, index] <= STRICT).sum()
            ),

            "tolerance_pass_count": int(
                (errors[:, index] <= TOLERANCE).sum()
            )
        }

    verification = {

        "status": status,

        "maximum_error": max_error,

        "mean_error": mean_error,

        "prediction_consistency_error": repeat_error,

        "strict_tolerance": STRICT,

        "maximum_tolerance": TOLERANCE,

        "strict_pass_count": int(strict_rows.sum()),

        "tolerance_pass_count": int(tolerance_rows.sum()),

        "explained_rows": len(X),

        "class_verification": class_verification
    }

    save_json(
        "health_additivity_report.json",
        verification
    )

    if status == "FAILED":

        raise ValueError(
            "SHAP additivity verification failed. "
            "Review health_additivity_report.json."
        )

    if status == "PASS_WITH_TOLERANCE":

        print(
            "WARNING: Approximate additivity accepted "
            "for prototype use only."
        )

    # =================================================
    # 16. GLOBAL FEATURE IMPORTANCE
    # =================================================

    importance = pd.DataFrame({

        "feature": features,

        "mean_absolute_shap": (
            np.abs(values).mean(axis=(0, 2))
        )
    })

    for index, label in enumerate(classes):

        importance[f"mean_abs_shap_{label}"] = (
            np.abs(
                values[:, :, index]
            ).mean(axis=0)
        )

    importance = importance.sort_values(
        "mean_absolute_shap",
        ascending=False
    ).reset_index(drop=True)

    importance.insert(
        0,
        "rank",
        range(1, len(features) + 1)
    )

    importance.to_csv(
        OUT / "health_feature_importance.csv",
        index=False
    )

    print("\nGLOBAL FEATURE IMPORTANCE")

    print(
        importance.to_string(index=False)
    )

    # =================================================
    # 17. GLOBAL FEATURE IMPORTANCE CHART
    # =================================================

    plot_data = importance.sort_values(
        "mean_absolute_shap",
        ascending=True
    )

    plt.figure(figsize=(11, 8))

    plt.barh(
        plot_data["feature"],
        plot_data["mean_absolute_shap"]
    )

    plt.xlabel("Mean absolute SHAP value")

    plt.ylabel("Input feature")

    plt.title(
        "Health Trend - Global Feature Importance"
    )

    plt.tight_layout()

    plt.savefig(
        OUT / "health_shap_importance.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close("all")

    print("\nGlobal SHAP chart: SUCCESS")

    # =================================================
    # 18. CLASS-WISE SHAP EXPLANATIONS
    # =================================================

    for index, label in enumerate(classes):

        print(
            f"\nGenerating class explanation: {label}"
        )

        class_explanation = shap.Explanation(

            values=values[:, :, index],

            base_values=bases[:, index],

            data=X_encoded,

            feature_names=features
        )

        class_importance = pd.DataFrame({

            "feature": features,

            "mean_absolute_shap": (
                np.abs(
                    values[:, :, index]
                ).mean(axis=0)
            ),

            "mean_signed_shap": (
                values[:, :, index].mean(axis=0)
            )
        })

        class_importance = (
            class_importance.sort_values(
                "mean_absolute_shap",
                ascending=False
            )
        )

        class_importance.to_csv(
            OUT / f"health_importance_{label}.csv",
            index=False
        )

        shap.plots.bar(
            class_explanation,
            max_display=14,
            show=False
        )

        plt.title(
            f"Health Trend - {label.title()} Class"
        )

        plt.tight_layout()

        plt.savefig(
            OUT / f"health_shap_bar_{label}.png",
            dpi=180,
            bbox_inches="tight"
        )

        plt.close("all")

        # Numeric-only beeswarm avoids suggesting
        # that category codes have ordinal meaning.

        numeric_indices = [
            features.index(col)
            for col in numeric_features
        ]

        numeric_explanation = shap.Explanation(

            values=values[
                :, numeric_indices, index
            ],

            base_values=bases[:, index],

            data=X_encoded[:, numeric_indices],

            feature_names=numeric_features
        )

        shap.plots.beeswarm(
            numeric_explanation,
            max_display=13,
            show=False
        )

        plt.title(
            f"{label.title()} - Numeric SHAP Contributions"
        )

        plt.tight_layout()

        plt.savefig(
            OUT / f"health_shap_beeswarm_{label}.png",
            dpi=180,
            bbox_inches="tight"
        )

        plt.close("all")

        print(
            f"{label.title()} class explanation: SUCCESS"
        )

    # =================================================
    # 19. IDENTIFY PREDICTED HEALTH CLASSES
    # =================================================

    predicted_indices = direct.argmax(axis=1)

    predicted_labels = [
        classes[index]
        for index in predicted_indices
    ]

    prediction_summary = pd.DataFrame({

        "user_id": sample.user_id,

        "actual_target": sample[TARGET],

        "predicted_health_trend": predicted_labels
    })

    for index, label in enumerate(classes):

        prediction_summary[f"probability_{label}"] = (
            direct[:, index]
        )

    prediction_summary.to_csv(
        OUT / "health_sample_predictions.csv",
        index=False
    )

    print("\nPREDICTED CLASS DISTRIBUTION")

    print(
        prediction_summary[
            "predicted_health_trend"
        ].value_counts()
    )

    # =================================================
    # 20. INDIVIDUAL HEALTH TREND EXPLANATION
    # =================================================

    row_index = 0

    class_index = int(
        predicted_indices[row_index]
    )

    predicted_class = classes[class_index]

    local = pd.DataFrame({

        "feature": features,

        "feature_value": (
            X.iloc[row_index].to_numpy()
        ),

        "shap_value": (
            values[row_index, :, class_index]
        )
    })

    local["absolute_shap"] = (
        local["shap_value"].abs()
    )

    local["direction"] = np.where(

        local["shap_value"] > 0,

        "increases_class_probability",

        np.where(

            local["shap_value"] < 0,

            "decreases_class_probability",

            "no_contribution"
        )
    )

    local = local.sort_values(
        "absolute_shap",
        ascending=False
    )

    local.to_csv(
        OUT / "health_local_explanation.csv",
        index=False
    )

    print("\nINDIVIDUAL HEALTH TREND EXPLANATION")

    print(
        "User ID:",
        sample.user_id.iloc[row_index]
    )

    print(
        "Predicted health trend:",
        predicted_class
    )

    print("\nCLASS PROBABILITIES")

    for index, label in enumerate(classes):

        print(
            label,
            ":",
            round(
                float(
                    direct[row_index, index]
                ) * 100,
                2
            ),
            "%"
        )

    print(
        "\nBase probability:",
        float(bases[row_index, class_index])
    )

    print(
        "Predicted probability:",
        float(direct[row_index, class_index])
    )

    print(
        "Reconstructed probability:",
        float(
            reconstructed[row_index, class_index]
        )
    )

    print("\nCONTRIBUTING FEATURES")

    print(local.to_string(index=False))

    # =================================================
    # 21. INDIVIDUAL WATERFALL CHART
    # =================================================

    display_values = np.array(
        [
            str(X.iloc[row_index][feature])
            for feature in features
        ],
        dtype=object
    )

    local_explanation = shap.Explanation(

        values=values[
            row_index, :, class_index
        ],

        base_values=float(
            bases[row_index, class_index]
        ),

        data=display_values,

        feature_names=features
    )

    shap.plots.waterfall(
        local_explanation,
        max_display=14,
        show=False
    )

    plt.title(
        f"Individual Health Trend - "
        f"{predicted_class.title()}"
    )

    plt.tight_layout()

    plt.savefig(
        OUT / "health_shap_waterfall.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close("all")

    print("\nIndividual SHAP waterfall: SUCCESS")

    # =================================================
    # 22. SAVE INDIVIDUAL CLASS EXPLANATIONS
    # =================================================

    individual_classes = {}

    for index, label in enumerate(classes):

        factors = pd.DataFrame({

            "feature": features,

            "feature_value": (
                X.iloc[row_index].to_numpy()
            ),

            "shap_value": (
                values[row_index, :, index]
            )
        })

        factors["absolute_shap"] = (
            factors.shap_value.abs()
        )

        factors = factors.sort_values(
            "absolute_shap",
            ascending=False
        )

        individual_classes[label] = {

            "predicted_probability": float(
                direct[row_index, index]
            ),

            "base_probability": float(
                bases[row_index, index]
            ),

            "reconstructed_probability": float(
                reconstructed[row_index, index]
            ),

            "reconstruction_error": float(
                errors[row_index, index]
            ),

            "factors": json.loads(
                factors.to_json(
                    orient="records"
                )
            )
        }

    positive_factors = local[
        local["shap_value"] > 0
    ]

    negative_factors = local[
        local["shap_value"] < 0
    ]

    explanation_report = {

        "project": "NutriCare AI",

        "model_id": "model3_health",

        "prediction_type": TARGET,

        "explanation_method": "Permutation SHAP",

        "user_id": str(
            sample.user_id.iloc[row_index]
        ),

        "predicted_health_trend": predicted_class,

        "class_probabilities": {

            label: float(
                direct[row_index, index]
            )

            for index, label in enumerate(classes)
        },

        "positive_factors": json.loads(
            positive_factors.to_json(
                orient="records"
            )
        ),

        "negative_factors": json.loads(
            negative_factors.to_json(
                orient="records"
            )
        ),

        "class_explanations": individual_classes,

        "additivity_status": status,

        "is_synthetic": True,

        "clinical_validation": False,

        "clinical_deployment_approved": False,

        "disclaimer": (
            "Explains a synthetic-data model prediction. "
            "Does not establish disease diagnosis, "
            "causal relationships or actual future health."
        )
    }

    save_json(
        "health_explanation.json",
        explanation_report
    )

    # =================================================
    # 23. SAVE ALL MULTICLASS SHAP VALUES
    # =================================================

    all_values = check.copy()

    for index, label in enumerate(classes):

        all_values[f"base_{label}"] = (
            bases[:, index]
        )

        for feature_index, feature in enumerate(
            features
        ):

            all_values[
                f"shap_{label}_{feature}"
            ] = values[
                :, feature_index, index
            ]

    all_values["is_synthetic"] = True

    all_values.to_csv(
        OUT / "health_shap_values.csv",
        index=False
    )

    # =================================================
    # 24. VERIFY MODEL FILE INTEGRITY
    # =================================================

    if digest(MODEL) != original_hash:

        raise ValueError(
            "Model file changed during explanation"
        )

    print("\nMODEL INTEGRITY VERIFICATION")

    print("Model file unchanged: YES")

    # =================================================
    # 25. FINAL XAI SUMMARY
    # =================================================

    summary = {

        **verification,

        "project": "NutriCare AI",

        "model_id": "model3_health",

        "method": "Permutation SHAP",

        "model_type": type(model).__name__,

        "target": TARGET,

        "classes": classes,

        "total_features": len(features),

        "numeric_features": len(numeric_features),

        "categorical_features": len(
            categorical_features
        ),

        "features": features,

        "background_rows": len(background),

        "permutations": PERMUTATIONS,

        "max_evaluations": max_evaluations,

        "training_users": int(
            train.user_id.nunique()
        ),

        "validation_users": int(
            val.user_id.nunique()
        ),

        "user_overlap": len(overlap),

        "model_sha256": original_hash,

        "model_file_unchanged": True,

        "prediction_wrapper_verified": True,

        "global_explanation": True,

        "individual_explanation": True,

        "class_explanations": True,

        "dataset_type": "synthetic",

        "model_retraining": False,

        "test_data_used": False,

        "fresh_independent_holdout": False,

        "clinical_validation": False,

        "clinical_deployment_approved": False
    }

    save_json(
        "health_xai_summary.json",
        summary
    )

    # =================================================
    # 26. FINAL TERMINAL OUTPUT
    # =================================================

    print("\n" + "=" * 70)

    print("FINAL HEALTH MODEL XAI SUMMARY")

    print("=" * 70)

    print("Model: Optimized health trend model")

    print("Explanation method: Permutation SHAP")

    print("Model type: Multiclass classification")

    print("Total features:", len(features))

    print("Numeric features:", len(numeric_features))

    print(
        "Categorical features:",
        len(categorical_features)
    )

    print("Total classes:", len(classes))

    print("Classes:", classes)

    print("Background rows:", len(background))

    print("Explained rows:", len(X))

    print("SHAP permutations:", PERMUTATIONS)

    print("Global explanation: SUCCESS")

    print("Individual explanation: SUCCESS")

    print("Class-wise explanation: SUCCESS")

    print("Prediction wrapper verification: SUCCESS")

    print("SHAP additivity verification:", status)

    print("Maximum additivity error:", max_error)

    print("Mean additivity error:", mean_error)

    print(
        "Strictly passing rows:",
        int(strict_rows.sum()),
        "/",
        len(X)
    )

    print(
        "Tolerance passing rows:",
        int(tolerance_rows.sum()),
        "/",
        len(X)
    )

    print("\nCLASS-WISE VERIFICATION")

    for label, result in class_verification.items():

        print(
            label,
            "| Max error:",
            result["maximum_error"],
            "| Tolerance pass:",
            result["tolerance_pass_count"],
            "/",
            len(X)
        )

    print("\nModel file unchanged: YES")

    print("Model retraining: NO")

    print("Test data used: NO")

    print("Fresh independent holdout: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print("Reports saved:", OUT)

    print("\n" + "=" * 70)

    print(
        "HEALTH MODEL SHAP EXPLAINABILITY COMPLETED"
    )

    print("=" * 70)


# =====================================================
# 27. EXECUTE MAIN FUNCTION
# =====================================================

if __name__ == "__main__":

    main()
