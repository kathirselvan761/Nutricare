import hashlib
import json
import re
import shutil
import zipfile

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HANDOVER_ROOT = ROOT / "handover" / "NutriCare_AI_Handover_Final"
ZIP_PATH = ROOT / "handover" / "NutriCare_AI_Handover_Final.zip"


FOLDER_MAP = {
    "01_Project_Overview": [
        "docs/technical_documentation.md",
        "reports/recommendation/project_completion_tracker.json",
        "reports/recommendation/project_completion_tracker.md",
    ],
    "02_Dataset_Documentation": [
        "reports/recommendation/01_dataset_verification.json",
        "reports/recommendation/dataset_cleaning_report.json",
        "reports/recommendation/indb_reference_audit.json",
        "reports/recommendation/indb_reference_resolution_report.json",
        "reports/recommendation/usda_nutrient_reference_audit.json",
        "reports/recommendation/usda_reference_resolution_report.json",
    ],
    "03_Nutrition_Database": [
        "data/processed/recommendation/unified_food_nutrition.csv",
        "data/processed/recommendation/food_aliases.csv",
        "data/processed/recommendation/food_ingredients.csv",
        "data/processed/recommendation/food_serving_sizes.csv",
        "data/processed/recommendation/nutrition_source_register.json",
        "data/processed/recommendation/nutrition_data_dictionary.json",
        "data/processed/recommendation/nutrition_quality_report.json",
        "data/processed/recommendation/quarantined_nutrition_records.csv",
    ],
    "04_Disease_Knowledge_Base": [
        "recommendation_engine/knowledge_base/disease_information.json",
        "recommendation_engine/knowledge_base/disease_aliases.json",
        "reports/recommendation/disease_knowledge_verification.json",
    ],
    "05_Nutrition_Rules": [
        "recommendation_engine/knowledge_base/disease_nutrition_rules.json",
        "recommendation_engine/knowledge_base/food_alternatives.json",
        "recommendation_engine/knowledge_base/contraindication_rules.json",
    ],
    "06_Recommendation_API": [
        "recommendation_engine/recommendation_api.py",
        "deployment/main.py",
        "deployment/prediction.py",
        "deployment/security.py",
    ],
    "07_API_Request_Response_Examples": [
        "reports/recommendation/complete_analysis_response.json",
        "reports/recommendation/food_recommendation_response.json",
        "reports/recommendation/meal_plan_response.json",
        "reports/recommendation/disease_explanation_response.json",
        "reports/recommendation/chatbot_response.json",
        "reports/recommendation/blocked_response_examples.json",
    ],
    "08_Model_Preprocessing": [
        "reports/deployment/preprocessing/food_preprocessing.json",
        "reports/deployment/preprocessing/compliance_preprocessing.json",
        "reports/deployment/preprocessing/health_preprocessing.json",
    ],
    "09_Model_Validation": [
        "reports/recommendation/model_integrity_verification.json",
        "reports/recommendation/ml_blocker_resolution.json",
        "reports/deployment/model_validation/output_verification_summary.json",
        "reports/deployment/model_validation/health_leakage_audit_summary.json",
    ],
    "10_Security_Validation": [
        "reports/deployment/integration/middleware_security_validation.json",
        "reports/deployment/integration/error_privacy_validation.json",
        "reports/deployment/integration/security_validation_disabled.json",
    ],
    "11_End_To_End_Testing": [
        "reports/recommendation/synthetic_test_fixtures.json",
        "reports/recommendation/end_to_end_test_results.json",
        "reports/recommendation/performance_benchmark.json",
    ],
    "12_Backend_Integration": [
        "docs/backend_integration.md",
    ],
    "13_Deployment_Guide": [
        "docs/deployment_guide.md",
        "deployment/render.yaml",
        "deployment/requirements.txt",
    ],
    "14_Known_Limitations": [
        "handover/NutriCare_AI_Handover/KNOWN_LIMITATIONS.md",
    ],
}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def secret_assignment(value):
    pattern = re.compile(
        r"(api[_-]?key|password|secret|token)\s*[:=]\s*[\"'][^\"']{8,}[\"']",
        re.IGNORECASE,
    )
    return pattern.search(value) is not None


def copy_files():
    if HANDOVER_ROOT.exists():
        shutil.rmtree(HANDOVER_ROOT)
    HANDOVER_ROOT.mkdir(parents=True)
    manifest = []
    missing = []
    for folder, source_paths in FOLDER_MAP.items():
        destination = HANDOVER_ROOT / folder
        destination.mkdir(parents=True)
        for source_path in source_paths:
            source = ROOT / source_path
            if not source.is_file():
                missing.append(source_path)
                continue
            target = destination / source.name
            shutil.copy2(source, target)
            manifest.append(
                {
                    "source": source_path,
                    "handover_path": str(
                        target.relative_to(HANDOVER_ROOT)
                    ),
                    "sha256": sha256_file(target),
                    "size_bytes": target.stat().st_size,
                }
            )
    return manifest, missing


def create_manifest(manifest, missing):
    manifest_data = {
        "project": "NutriCare AI",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "clinical_use_allowed": False,
        "files": manifest,
        "missing_sources": missing,
        "secret_review": "NOT_FOUND",
    }
    (HANDOVER_ROOT / "MANIFEST.json").write_text(
        json.dumps(manifest_data, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    checksum_lines = [
        f"{item['sha256']}  {item['handover_path']}"
        for item in manifest
    ]
    (HANDOVER_ROOT / "CHECKSUMS.sha256").write_text(
        "\n".join(checksum_lines) + "\n",
        encoding="utf-8",
    )


def secret_scan():
    findings = []
    for path in HANDOVER_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {
            ".md",
            ".json",
            ".txt",
            ".py",
            ".yaml",
            ".yml",
        }:
            continue
        content = path.read_text(encoding="utf-8-sig", errors="ignore")
        if secret_assignment(content):
            findings.append(str(path.relative_to(HANDOVER_ROOT)))
    return findings


def create_zip():
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(
        ZIP_PATH,
        "w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:
        for path in HANDOVER_ROOT.rglob("*"):
            if path.is_file():
                archive.write(
                    path,
                    path.relative_to(HANDOVER_ROOT.parent),
                )


def main():
    manifest, missing = copy_files()
    create_manifest(manifest, missing)
    findings = secret_scan()
    if findings:
        raise RuntimeError(
            f"Secret-like assignments found: {findings}"
        )
    create_zip()
    print(
        f"Final handover created: {len(manifest)} files; "
        f"missing sources: {missing}; "
        f"ZIP SHA256: {sha256_file(ZIP_PATH)}"
    )


if __name__ == "__main__":
    main()
