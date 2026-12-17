
from pathlib import Path
from datetime import datetime
import hashlib
import json

import pandas as pd


# ==========================================================
# NUTRICARE AI
# STEP 32 - FINAL EXPLAINABLE AI REPORT
# ==========================================================

BASE = Path(__file__).resolve().parent.parent

XAI_DIR = BASE / "reports" / "xai"

MODEL_DIR = BASE / "models" / "optimized"

PATIENT_DIR = XAI_DIR / "patient_explanations"

OUT = XAI_DIR / "final_report"

OUT.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 1. MODEL CONFIGURATION
# ==========================================================

MODELS = {
    "model1_food": {
        "name": "Food Preference Ranking",
        "algorithm": "LightGBM",
        "filename": "food_recommendation_model.joblib",
        "features": 28,
        "patient_key": "food_recommendation"
    },

    "model2_compliance": {
        "name": "Dietary Compliance Prediction",
        "algorithm": "LightGBM",
        "filename": "dietary_compliance_model.joblib",
        "features": 8,
        "patient_key": "dietary_compliance"
    },

    "model3_health": {
        "name": "Health Trend Prediction",
        "algorithm": "XGBoost",
        "filename": "health_trend_model.joblib",
        "features": 14,
        "patient_key": "health_trend"
    }
}


# ==========================================================
# 2. HELPER FUNCTIONS
# ==========================================================

def read_json(path):

    if not path.is_file():
        raise FileNotFoundError(path)

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def save_json(path, data):

    path.write_text(
        json.dumps(
            data,
            indent=2,
            allow_nan=False
        ),
        encoding="utf-8"
    )


def file_hash(path):

    sha = hashlib.sha256()

    with path.open("rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            sha.update(block)

    return sha.hexdigest()


# ==========================================================
# 3. FIND PATIENT EXPLANATION REPORT
# ==========================================================

def find_patient_report():

    reports = list(
        PATIENT_DIR.glob(
            "*/patient_engine_summary.json"
        )
    )

    if not reports:

        raise FileNotFoundError(
            "Step 31 patient summary not found."
        )

    reports.sort(
        key=lambda path: path.stat().st_mtime,
        reverse=True
    )

    summary_path = reports[0]

    summary = read_json(summary_path)

    patient_path = (
        summary_path.parent
        / "patient_explanation.json"
    )

    patient = read_json(patient_path)

    patient_id = summary.get("patient_id")

    if not patient_id:

        raise ValueError(
            "Patient ID missing"
        )

    if patient["patient"]["user_id"] != patient_id:

        raise ValueError(
            "Patient identity mismatch"
        )

    if patient["patient"].get("is_synthetic") is not True:

        raise ValueError(
            "Only synthetic demo reports are supported"
        )

    return summary, patient, summary_path


# ==========================================================
# 4. VERIFY MODEL AND XAI REPORTS
# ==========================================================

def verify_models(patient, patient_id):

    results = []

    inventory = []

    errors = []

    for model_id, config in MODELS.items():

        print("\n" + "=" * 65)

        print("VERIFYING:", config["name"])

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

        report_folder = XAI_DIR / model_id

        model_errors = []

        current_hash = None

        metadata_verified = False

        hash_verified = False

        identity_verified = False

        shap_verified = False

        feature_count_verified = False

        patient_result = patient.get(
            config["patient_key"],
            {}
        )

        # Verify model file

        if model_path.is_file():

            current_hash = file_hash(
                model_path
            )

        else:

            model_errors.append(
                "Model file missing"
            )

        # Verify metadata

        try:

            metadata = read_json(
                metadata_path
            )

            if not isinstance(metadata, dict):

                raise ValueError(
                    "Invalid metadata format"
                )

            metadata_verified = bool(metadata)

            if not metadata_verified:

                model_errors.append(
                    "Empty model metadata"
                )

        except Exception as error:

            model_errors.append(
                f"Metadata error: {error}"
            )

        # Inventory existing XAI reports

        report_files = []

        if report_folder.is_dir():

            report_files = sorted(
                path
                for path in report_folder.rglob("*")
                if path.is_file()
            )

        if not report_files:

            model_errors.append(
                "Existing XAI reports missing"
            )

        for path in report_files:

            inventory.append({
                "model_id": model_id,
                "filename": path.name,
                "relative_path": str(
                    path.relative_to(BASE)
                ),
                "size_bytes": path.stat().st_size
            })

        # Verify Step 31 prediction status

        if patient_result.get("status") != "SUCCESS":

            model_errors.append(
                "Patient explanation unsuccessful"
            )

        # Verify same patient identity

        identity_verified = (
            patient_result.get("user_id")
            == patient_id
        )

        if not identity_verified:

            model_errors.append(
                "Patient identity mismatch"
            )

        # Verify model integrity

        recorded_hash = patient_result.get(
            "model_sha256"
        )

        hash_verified = (
            current_hash is not None
            and current_hash == recorded_hash
        )

        if not hash_verified:

            model_errors.append(
                "Model hash verification failed"
            )

        # Verify SHAP status and error

        shap_status = patient_result.get(
            "shap_status",
            "UNAVAILABLE"
        )

        max_error = patient_result.get(
            "maximum_additivity_error"
        )

        valid_error = (
            isinstance(max_error, (int, float))
            and 0 <= max_error <= 1e-3
        )

        shap_verified = (
            shap_status in {
                "STRICT_PASS",
                "PASS_WITH_TOLERANCE"
            }
            and valid_error
        )

        if shap_status == "STRICT_PASS":

            shap_verified = (
                shap_verified
                and max_error <= 1e-5
            )

        if not shap_verified:

            model_errors.append(
                "SHAP verification failed"
            )

        # Verify explanation feature count

        factors = patient_result.get(
            "all_factors",
            []
        )

        feature_names = [
            item.get("feature")
            for item in factors
            if isinstance(item, dict)
        ]

        feature_count_verified = (
            len(factors) == config["features"]
            and len(set(feature_names))
            == config["features"]
            and None not in feature_names
        )

        if not feature_count_verified:

            model_errors.append(
                "Explanation feature count mismatch"
            )

        # Final model verification

        status = (
            "SUCCESS"
            if not model_errors
            else "FAILED"
        )

        result = {
            "model_id": model_id,
            "model_name": config["name"],
            "algorithm": config["algorithm"],
            "expected_features": config["features"],
            "explained_features": len(factors),
            "feature_count_verified": (
                feature_count_verified
            ),
            "metadata_verified": metadata_verified,
            "report_files_found": len(report_files),
            "patient_identity_verified": (
                identity_verified
            ),
            "model_hash_verified": hash_verified,
            "shap_status": shap_status,
            "maximum_additivity_error": max_error,
            "shap_verified": shap_verified,
            "verification_status": status,
            "clinical_deployment_approved": False
        }

        results.append(result)

        for error in model_errors:

            errors.append({
                "model_id": model_id,
                "error": error
            })

        print("Algorithm:", config["algorithm"])

        print(
            "Explained features:",
            len(factors)
        )

        print(
            "XAI report files:",
            len(report_files)
        )

        print(
            "Model hash verified:",
            hash_verified
        )

        print(
            "Patient identity verified:",
            identity_verified
        )

        print(
            "SHAP status:",
            shap_status
        )

        print(
            "Maximum additivity error:",
            max_error
        )

        print("Verification:", status)

    return results, inventory, errors


# ==========================================================
# 5. VERIFY PATIENT ENGINE SUMMARY
# ==========================================================

def verify_patient_summary(summary, patient):

    errors = []

    required_checks = {

        "engine_status": "SUCCESS",

        "total_models": 3,

        "models_successfully_explained": 3,

        "models_unavailable": 0,

        "explanation_errors": 0,

        "same_patient_identity_verified": True,

        "model_files_unchanged": True,

        "simple_english_explanations": True,

        "model_retraining": False,

        "test_data_used": False
    }

    for key, expected in required_checks.items():

        actual = summary.get(key)

        if actual != expected:

            errors.append({
                "model_id": "patient_engine",
                "error": (
                    f"{key}: expected {expected}, "
                    f"found {actual}"
                )
            })

    if patient.get("engine_status") != "SUCCESS":

        errors.append({
            "model_id": "patient_engine",
            "error": "Patient report status failed"
        })

    return errors


# ==========================================================
# 6. GENERATE HUMAN READABLE REPORT
# ==========================================================

def generate_text_report(summary, results, errors):

    lines = [

        "NUTRICARE AI",

        "FINAL EXPLAINABLE AI REPORT",

        "=" * 65,

        "",

        "Generated: " + summary["generated_at"],

        "Patient ID: " + summary["patient_id"],

        "Dataset type: SYNTHETIC",

        "",

        "MODEL EXPLAINABILITY RESULTS",

        "-" * 65
    ]

    for result in results:

        lines.extend([

            "",

            result["model_name"],

            "Algorithm: " + result["algorithm"],

            "Explained features: "
            + str(result["explained_features"]),

            "SHAP status: "
            + result["shap_status"],

            "Maximum additivity error: "
            + str(result["maximum_additivity_error"]),

            "Model integrity: "
            + str(result["model_hash_verified"]),

            "Verification: "
            + result["verification_status"]
        ])

    lines.extend([

        "",

        "FINAL SUMMARY",

        "-" * 65,

        "Models verified: "
        + str(summary["models_verified"]),

        "Verification errors: "
        + str(summary["verification_errors"]),

        "XAI report status: "
        + summary["final_status"],

        "",

        "SAFETY AND LIMITATIONS",

        "-" * 65,

        "Fresh independent holdout: PENDING",

        "Nutrition verification: PENDING",

        "Doctor approval: PENDING",

        "Clinical validation: PENDING",

        "Clinical deployment: NOT APPROVED",

        "",

        "SHAP explains model behaviour, not medical causation.",

        "Food ordering probability is not medical suitability.",

        "Patient observation times are not synchronized.",

        "Synthetic predictions are for prototype demonstration.",

        "Existing report files were inventoried, not independently recalculated.",

        "No model retraining or new SHAP calculation was performed."
    ])

    if errors:

        lines.extend([
            "",
            "VERIFICATION ERRORS",
            "-" * 65
        ])

        for error in errors:

            lines.append(
                error["model_id"]
                + ": "
                + error["error"]
            )

    return "\n".join(lines)


# ==========================================================
# 7. MAIN FUNCTION
# ==========================================================

def main():

    print("=" * 65)

    print("NUTRICARE AI - FINAL XAI REPORT")

    print("=" * 65)

    # Load Step 31 reports

    patient_summary, patient, source_path = (
        find_patient_report()
    )

    patient_id = patient_summary["patient_id"]

    print("\nPATIENT INFORMATION")

    print("Patient ID:", patient_id)

    print("Dataset type: SYNTHETIC")

    # Verify all three models

    results, inventory, errors = verify_models(
        patient,
        patient_id
    )

    errors.extend(
        verify_patient_summary(
            patient_summary,
            patient
        )
    )

    verified = sum(
        result["verification_status"] == "SUCCESS"
        for result in results
    )

    shap_passed = sum(
        result["shap_verified"]
        for result in results
    )

    integrity_passed = sum(
        result["model_hash_verified"]
        for result in results
    )

    final_status = (
        "SUCCESS"
        if verified == 3 and not errors
        else "FAILED"
    )

    # Final summary

    summary = {

        "project": "NutriCare AI",

        "step": 32,

        "generated_at": (
            datetime.now()
            .astimezone()
            .isoformat()
        ),

        "patient_id": patient_id,

        "is_synthetic": True,

        "total_models": len(MODELS),

        "models_verified": verified,

        "models_passing_shap": shap_passed,

        "models_passing_integrity": integrity_passed,

        "total_model_features": sum(
            config["features"]
            for config in MODELS.values()
        ),

        "xai_report_files_found": len(inventory),

        "verification_errors": len(errors),

        "patient_engine_status": (
            patient_summary["engine_status"]
        ),

        "same_patient_identity_verified": all(
            result["patient_identity_verified"]
            for result in results
        ),

        "model_retraining": False,

        "new_shap_calculation": False,

        "test_data_used": False,

        "fresh_independent_holdout": "PENDING",

        "nutrition_verification": "PENDING",

        "synchronized_observation_time": (
            "NOT VERIFIED"
        ),

        "doctor_approval": "PENDING",

        "clinical_validation": "PENDING",

        "clinical_deployment_approved": False,

        "final_status": final_status,

        "source_patient_summary": str(
            source_path.relative_to(BASE)
        ),

        "model_results": results,

        "errors": errors
    }

    # Save model comparison

    comparison_path = (
        OUT / "final_xai_model_comparison.csv"
    )

    pd.DataFrame(results).to_csv(
        comparison_path,
        index=False
    )

    # Save report inventory

    inventory_path = (
        OUT / "xai_report_inventory.csv"
    )

    pd.DataFrame(
        inventory,
        columns=[
            "model_id",
            "filename",
            "relative_path",
            "size_bytes"
        ]
    ).to_csv(
        inventory_path,
        index=False
    )

    # Save final JSON report

    json_path = OUT / "final_xai_summary.json"

    save_json(
        json_path,
        summary
    )

    # Save human readable report

    text_path = OUT / "final_xai_report.txt"

    text_path.write_text(

        generate_text_report(
            summary,
            results,
            errors
        ),

        encoding="utf-8"
    )

    # Save error report

    pd.DataFrame(
        errors,
        columns=["model_id", "error"]
    ).to_csv(
        OUT / "xai_verification_errors.csv",
        index=False
    )

    # Display final comparison

    print("\n" + "=" * 65)

    print("FINAL MODEL XAI COMPARISON")

    print("=" * 65)

    columns = [

        "model_id",

        "algorithm",

        "explained_features",

        "shap_status",

        "verification_status"
    ]

    print(
        pd.DataFrame(results)[columns]
        .to_string(index=False)
    )

    # Display final summary

    print("\n" + "=" * 65)

    print("FINAL EXPLAINABLE AI SUMMARY")

    print("=" * 65)

    print("Patient ID:", patient_id)

    print("Total models:", len(MODELS))

    print("Models verified:", verified)

    print("Models passing SHAP:", shap_passed)

    print(
        "Models passing integrity:",
        integrity_passed
    )

    print(
        "Total model features:",
        summary["total_model_features"]
    )

    print(
        "XAI report files found:",
        len(inventory)
    )

    print("Verification errors:", len(errors))

    print("Model retraining: NO")

    print("New SHAP calculation: NO")

    print("Test data used: NO")

    print("Fresh independent holdout: PENDING")

    print("Nutrition verification: PENDING")

    print("Doctor approval: PENDING")

    print("Clinical validation: PENDING")

    print("Clinical deployment: NOT APPROVED")

    print("Final status:", final_status)

    print("Reports saved:", OUT)

    print("\n" + "=" * 65)

    if final_status == "SUCCESS":

        print(
            "FINAL EXPLAINABLE AI REPORT COMPLETED"
        )

    else:

        print(
            "FINAL EXPLAINABLE AI REPORT FAILED"
        )

        for error in errors:

            print(
                error["model_id"],
                ":",
                error["error"]
            )

        raise SystemExit(1)

    print("=" * 65)


# ==========================================================
# 8. EXECUTE MAIN FUNCTION
# ==========================================================

if __name__ == "__main__":
    main()
