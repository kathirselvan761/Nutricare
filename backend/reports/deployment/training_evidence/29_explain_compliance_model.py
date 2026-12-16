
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
# STEP 12.3 - COMPLIANCE MODEL SHAP EXPLAINABILITY
# =====================================================


# =====================================================
# 1. PROJECT CONFIGURATION
# =====================================================

BASE = Path(__file__).resolve().parent.parent

MODEL = (
    BASE
    / "models"
    / "optimized"
    / "model2_compliance"
    / "dietary_compliance_model.joblib"
)

META = MODEL.parent / "model_metadata.json"

DATA = (
    BASE
    / "data"
    / "splits"
    / "model2_compliance"
)

OUT = (
    BASE
    / "reports"
    / "xai"
    / "model2_compliance"
)

OUT.mkdir(parents=True, exist_ok=True)

SEED = 42

BACKGROUND_SIZE = 50
EXPLANATION_SIZE = 100
PERMUTATIONS = 10

STRICT = 1e-5
TOLERANCE = 1e-3

EXPECTED = {
    "health_compliance_rate",
    "previous_week_compliance",
    "compliance_rolling_3weeks",
    "compliance_rolling_4weeks",
    "compliance_std_4weeks",
    "weekly_compliance_change",
    "month",
    "week_of_year"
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


# =====================================================
# 3. MAIN FUNCTION
# =====================================================

def main():

    print("=" * 70)

    print(
        "NUTRICARE AI - COMPLIANCE MODEL EXPLAINABILITY"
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

    features = metadata.get(
        "feature_columns"
    )

    fitted_names = getattr(
        model,
        "feature_names_in_",
        None
    )

    if not features and fitted_names is not None:

        features = list(fitted_names)

    if (
        not isinstance(features, list)
        or len(features) != 8
        or set(features) != EXPECTED
    ):

        raise ValueError(
            f"Unexpected feature metadata: {features}. "
            "Inspect trained model metadata."
        )

    if fitted_names is not None:

        if list(fitted_names) != features:

            raise ValueError(
                "Model feature order mismatch"
            )

    if not callable(
        getattr(model, "predict", None)
    ):

        raise TypeError(
            "Saved model does not expose predict()"
        )

    print("\nMODEL INFORMATION")

    print("Model type:", type(model).__name__)

    print("Total input features:", len(features))

    print("Numeric features: 8")

    print("Categorical features: 0")

    print("Model loading: SUCCESS")

    print("Feature verification: SUCCESS")

    print("\nINPUT FEATURES")

    for index, feature in enumerate(
        features,
        start=1
    ):

        print(f"{index}. {feature}")

    # =================================================
    # 6. LOAD TRAINING AND VALIDATION DATA
    # =================================================

    required_columns = features + ["user_id"]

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
            f"Train-validation user overlap: "
            f"{len(overlap)}"
        )

    print("\nDATASET INFORMATION")

    print("Training rows:", len(train))

    print("Validation rows:", len(val))

    print(
        "Training users:",
        train.user_id.nunique()
    )

    print(
        "Validation users:",
        val.user_id.nunique()
    )

    print("User overlap: 0")

    print("Test data used: NO")

    # =================================================
    # 7. PREPARE NUMERIC FEATURES
    # =================================================

    def prepare(frame):

        return (
            frame[features]
            .apply(
                pd.to_numeric,
                errors="raise"
            )
            .replace(
                [np.inf, -np.inf],
                np.nan
            )
            .astype("float64")
        )

    background = prepare(
        train.sample(
            min(BACKGROUND_SIZE, len(train)),
            random_state=SEED
        )
    )

    sample = val.sample(
        min(EXPLANATION_SIZE, len(val)),
        random_state=SEED
    ).reset_index(drop=True)

    X = prepare(sample)

    print("\nSHAP SAMPLE INFORMATION")

    print("Background rows:", len(background))

    print("Explanation rows:", len(X))

    # =================================================
    # 8. PREDICTION WRAPPER
    # =================================================

    def predict(values):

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

        result = np.asarray(
            model.predict(frame),
            dtype=np.float64
        )

        if (
            result.shape != (len(frame),)
            or not np.isfinite(result).all()
        ):

            raise ValueError(
                "Invalid regression predictions"
            )

        return result

    direct = np.asarray(
        model.predict(X),
        dtype=np.float64
    )

    wrapped = predict(
        X.to_numpy()
    )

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

    print(
        "Prediction wrapper verification: SUCCESS"
    )

    # =================================================
    # 9. GENERATE SHAP EXPLANATIONS
    # =================================================

    print("\nGENERATING SHAP EXPLANATIONS...")

    print("Method: Permutation SHAP")

    print("Target: next_week_compliance")

    print("Permutations:", PERMUTATIONS)

    masker = shap.maskers.Independent(
        background.to_numpy(),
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
        X.to_numpy(),
        max_evals=max_evaluations
    )

    values = np.asarray(
        explanation.values,
        dtype=np.float64
    )

    bases = np.asarray(
        explanation.base_values,
        dtype=np.float64
    ).reshape(-1)

    if bases.size == 1:

        bases = np.repeat(
            bases,
            len(X)
        )

    if (
        values.shape != (
            len(X),
            len(features)
        )
        or bases.shape != (len(X),)
    ):

        raise ValueError(
            "Unexpected SHAP output shape"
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
    # 10. SHAP ADDITIVITY VERIFICATION
    # =================================================

    reconstructed = (
        bases + values.sum(axis=1)
    )

    errors = np.abs(
        reconstructed - direct
    )

    max_error = float(
        errors.max()
    )

    mean_error = float(
        errors.mean()
    )

    repeat_error = float(
        np.max(
            np.abs(
                predict(X.to_numpy()) - direct
            )
        )
    )

    if max_error <= STRICT:

        status = "STRICT_PASS"

    elif max_error <= TOLERANCE:

        status = "PASS_WITH_TOLERANCE"

    else:

        status = "FAILED"

    if repeat_error > 1e-6:

        status = "FAILED"

    strict_pass_count = int(
        (errors <= STRICT).sum()
    )

    tolerance_pass_count = int(
        (errors <= TOLERANCE).sum()
    )

    print("\nSHAP VERIFICATION")

    print(
        "Prediction consistency error:",
        repeat_error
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
        "Strictly passing rows:",
        strict_pass_count,
        "/",
        len(X)
    )

    print(
        "Tolerance passing rows:",
        tolerance_pass_count,
        "/",
        len(X)
    )

    print(
        "SHAP additivity verification:",
        status
    )

    # =================================================
    # 11. SAVE ADDITIVITY VERIFICATION REPORT
    # =================================================

    check = pd.DataFrame({

        "user_id": sample.user_id,

        "actual_prediction": direct,

        "reconstructed_prediction": reconstructed,

        "base_value": bases,

        "absolute_error": errors,

        "strict_pass": errors <= STRICT,

        "tolerance_pass": errors <= TOLERANCE
    })

    check.to_csv(
        OUT / "compliance_shap_additivity_check.csv",
        index=False
    )

    verification = {

        "status": status,

        "maximum_error": max_error,

        "mean_error": mean_error,

        "p95_error": float(
            np.percentile(errors, 95)
        ),

        "prediction_consistency_error": (
            repeat_error
        ),

        "strict_tolerance": STRICT,

        "maximum_tolerance": TOLERANCE,

        "strict_pass_count": strict_pass_count,

        "tolerance_pass_count": (
            tolerance_pass_count
        ),

        "explained_rows": len(X)
    }

    save_json(
        "compliance_additivity_report.json",
        verification
    )

    if status == "FAILED":

        raise ValueError(
            "SHAP verification failed. "
            "Review compliance_additivity_report.json"
        )

    if status == "PASS_WITH_TOLERANCE":

        print(
            "WARNING: Approximate additivity "
            "accepted for prototype use only."
        )

    # =================================================
    # 12. GLOBAL FEATURE IMPORTANCE
    # =================================================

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
        range(1, len(features) + 1)
    )

    importance.to_csv(
        OUT / "compliance_feature_importance.csv",
        index=False
    )

    print("\nGLOBAL FEATURE IMPORTANCE")

    print(
        importance.to_string(index=False)
    )

    # =================================================
    # 13. GLOBAL SHAP BAR CHART
    # =================================================

    shap.plots.bar(
        explanation,
        max_display=8,
        show=False
    )

    plt.title(
        "Dietary Compliance - Global SHAP Importance"
    )

    plt.tight_layout()

    plt.savefig(
        OUT / "compliance_shap_importance.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close("all")

    print("\nGlobal SHAP chart: SUCCESS")

    # =================================================
    # 14. SHAP BEESWARM CHART
    # =================================================

    shap.plots.beeswarm(
        explanation,
        max_display=8,
        show=False
    )

    plt.title(
        "Dietary Compliance - Feature Contributions"
    )

    plt.tight_layout()

    plt.savefig(
        OUT / "compliance_shap_beeswarm.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close("all")

    print("SHAP beeswarm chart: SUCCESS")

    # =================================================
    # 15. INDIVIDUAL PREDICTION EXPLANATION
    # =================================================

    local = pd.DataFrame({

        "feature": features,

        "feature_value": (
            X.iloc[0].to_numpy()
        ),

        "shap_value": values[0]
    })

    local["absolute_shap"] = (
        local.shap_value.abs()
    )

    local["direction"] = np.where(

        local.shap_value > 0,

        "increases_prediction",

        np.where(

            local.shap_value < 0,

            "decreases_prediction",

            "no_contribution"
        )
    )

    local = local.sort_values(
        "absolute_shap",
        ascending=False
    )

    local.to_csv(
        OUT / "compliance_local_explanation.csv",
        index=False
    )

    print("\nINDIVIDUAL COMPLIANCE EXPLANATION")

    print(
        "User ID:",
        sample.user_id.iloc[0]
    )

    print(
        "Base compliance:",
        round(float(bases[0]), 6)
    )

    print(
        "Predicted next week compliance:",
        round(float(direct[0]), 6)
    )

    print(
        "Predicted compliance percentage:",
        round(float(direct[0]) * 100, 2)
    )

    print(
        "Reconstructed prediction:",
        round(float(reconstructed[0]), 6)
    )

    print(
        "Reconstruction error:",
        float(errors[0])
    )

    print("\nCONTRIBUTING FEATURES")

    print(
        local.to_string(index=False)
    )

    # =================================================
    # 16. INDIVIDUAL SHAP WATERFALL CHART
    # =================================================

    shap.plots.waterfall(
        explanation[0],
        max_display=8,
        show=False
    )

    plt.title(
        "Dietary Compliance - Individual Explanation"
    )

    plt.tight_layout()

    plt.savefig(
        OUT / "compliance_shap_waterfall.png",
        dpi=180,
        bbox_inches="tight"
    )

    plt.close("all")

    print("\nSHAP waterfall chart: SUCCESS")

    # =================================================
    # 17. POSITIVE AND NEGATIVE FACTORS
    # =================================================

    positive_factors = local[
        local["shap_value"] > 0
    ]

    negative_factors = local[
        local["shap_value"] < 0
    ]

    print("\nPOSITIVE COMPLIANCE FACTORS")

    print(
        positive_factors.to_string(index=False)
    )

    print("\nNEGATIVE COMPLIANCE FACTORS")

    print(
        negative_factors.to_string(index=False)
    )

    # =================================================
    # 18. SAVE INDIVIDUAL EXPLANATION JSON
    # =================================================

    explanation_report = {

        "project": "NutriCare AI",

        "model_id": "model2_compliance",

        "prediction_type": "next_week_compliance",

        "explanation_method": "Permutation SHAP",

        "user_id": str(
            sample.user_id.iloc[0]
        ),

        "predicted_compliance": float(
            direct[0]
        ),

        "predicted_compliance_percentage": float(
            direct[0] * 100
        ),

        "prediction_within_valid_range": bool(
            0 <= direct[0] <= 1
        ),

        "base_compliance": float(
            bases[0]
        ),

        "reconstructed_prediction": float(
            reconstructed[0]
        ),

        "reconstruction_error": float(
            errors[0]
        ),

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

        "factors": json.loads(
            local.to_json(
                orient="records"
            )
        ),

        "additivity_status": status,

        "is_synthetic": True,

        "clinical_validation": False,

        "disclaimer": (
            "Explains a synthetic-data model prediction, "
            "not causal effects or actual patient adherence."
        )
    }

    save_json(
        "compliance_explanation.json",
        explanation_report
    )

    # =================================================
    # 19. SAVE ALL SHAP CONTRIBUTIONS
    # =================================================

    all_values = pd.DataFrame(

        values,

        columns=[
            "shap_" + col
            for col in features
        ]
    )

    all_values = pd.concat(
        [check, all_values],
        axis=1
    )

    all_values["is_synthetic"] = True

    all_values.to_csv(
        OUT / "compliance_shap_values.csv",
        index=False
    )

    # =================================================
    # 20. VERIFY MODEL FILE INTEGRITY
    # =================================================

    if digest(MODEL) != original_hash:

        raise ValueError(
            "Model file changed during explanation"
        )

    print("\nMODEL INTEGRITY VERIFICATION")

    print("Model file unchanged: YES")

    # =================================================
    # 21. CHECK PREDICTION RANGE
    # =================================================

    outside = int(
        (
            (direct < 0)
            | (direct > 1)
        ).sum()
    )

    print(
        "Predictions outside [0, 1]:",
        outside
    )

    if outside:

        print(
            "WARNING: Regression predictions "
            "outside valid compliance range. "
            "Predictions are not clipped for SHAP."
        )

    # =================================================
    # 22. SAVE FINAL XAI SUMMARY
    # =================================================

    summary = {

        **verification,

        "project": "NutriCare AI",

        "model_id": "model2_compliance",

        "method": "Permutation SHAP",

        "total_features": len(features),

        "numeric_features": 8,

        "categorical_features": 0,

        "features": features,

        "background_rows": len(background),

        "permutations": PERMUTATIONS,

        "max_evaluations": max_evaluations,

        "model_sha256": original_hash,

        "model_file_unchanged": True,

        "prediction_wrapper_verified": True,

        "predictions_outside_unit_interval": (
            outside
        ),

        "dataset_type": "synthetic",

        "model_retraining": False,

        "test_data_used": False,

        "fresh_independent_holdout": False,

        "clinical_validation": False,

        "clinical_deployment_approved": False
    }

    save_json(
        "compliance_xai_summary.json",
        summary
    )

    # =================================================
    # 23. FINAL TERMINAL SUMMARY
    # =================================================

    print("\n" + "=" * 70)

    print(
        "FINAL COMPLIANCE MODEL XAI SUMMARY"
    )

    print("=" * 70)

    print("Model: Optimized compliance model")

    print("Explanation method: Permutation SHAP")

    print("Total features:", len(features))

    print("Numeric features: 8")

    print("Categorical features: 0")

    print("Background rows:", len(background))

    print("Explained rows:", len(X))

    print("SHAP permutations:", PERMUTATIONS)

    print("Global explanation: SUCCESS")

    print("Individual explanation: SUCCESS")

    print(
        "Prediction wrapper verification: SUCCESS"
    )

    print(
        "SHAP additivity verification:",
        status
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
        len(X)
    )

    print(
        "Tolerance passing rows:",
        tolerance_pass_count,
        "/",
        len(X)
    )

    print(
        "Predictions outside [0, 1]:",
        outside
    )

    print("Model file unchanged: YES")

    print("Model retraining: NO")

    print("Test data used: NO")

    print("Fresh independent holdout: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print("Reports saved:", OUT)

    print("\n" + "=" * 70)

    print(
        "COMPLIANCE MODEL SHAP EXPLAINABILITY COMPLETED"
    )

    print("=" * 70)


# =====================================================
# 24. EXECUTE MAIN FUNCTION
# =====================================================

if __name__ == "__main__":

    main()
