import json
import subprocess

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "recommendation"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


MODULE_STATUSES = {
    "31_patient_explanation_engine.py": {
        "status": "PARTIALLY_COMPLETED",
        "scope": "ML-only patient explanation; disease and nutrition explanation modules remain separate.",
    },
    "32_final_xai_report.py": {
        "status": "COMPLETED",
        "scope": "Final XAI report generation and model verification.",
    },
    "33_nutrition_database_setup.py": {
        "status": "COMPLETED",
        "scope": "Existing nutrition catalogue setup and source register.",
    },
    "34_nutrition_database_validation.py": {
        "status": "COMPLETED",
        "scope": "Existing nutrition database validation; records remain candidates until clinical review.",
    },
    "34B_nutrition_source_analysis.py": {
        "status": "COMPLETED",
        "scope": "Nutrition source and column analysis.",
    },
    "34C_food_recipe_matching.py": {
        "status": "COMPLETED",
        "scope": "Food and recipe matching candidates.",
    },
    "34D_fix_source_candidates.py": {
        "status": "COMPLETED",
        "scope": "Source candidate correction.",
    },
    "34D_nutrition_data_import.py": {
        "status": "COMPLETED",
        "scope": "Nutrition staging import with source verification.",
    },
    "34E_nutrition_allergen_verification.py": {
        "status": "COMPLETED",
        "scope": "Allergen review and verification staging.",
    },
    "35_disease_nutrition_rules_engine.py": {
        "status": "PARTIALLY_COMPLETED",
        "scope": "Prototype disease rules; clinical thresholds and evidence remain pending.",
    },
    "36_patient_nutrition_profile.py": {
        "status": "PARTIALLY_COMPLETED",
        "scope": "Existing profile validation and BMI; full patient profile contract remains incomplete.",
    },
    "37_food_safety_filtering.py": {
        "status": "PARTIALLY_COMPLETED",
        "scope": "Research safety filtering; clinical release remains disabled.",
    },
    "38_personalized_food_recommendation.py": {
        "status": "PARTIALLY_COMPLETED",
        "scope": "Research-only hybrid ranking; clinical recommendation pipeline remains incomplete.",
    },
    "39_daily_meal_plan_generation.py": {
        "status": "PARTIALLY_COMPLETED",
        "scope": "Research daily meal plan prototype; clinical plan generation is disabled.",
    },
    "40_deployment_model_verification.py": {
        "status": "COMPLETED",
        "scope": "Model artifact and deployment verification.",
    },
    "41_deployment_dependencies.py": {
        "status": "COMPLETED",
        "scope": "Deployment dependency configuration verification.",
    },
    "42_prediction_schema_verification.py": {
        "status": "COMPLETED",
        "scope": "Prediction schema verification.",
    },
    "43_food_prediction_test.py": {
        "status": "COMPLETED",
        "scope": "Food prediction regression test.",
    },
    "44_combined_prediction_test.py": {
        "status": "COMPLETED",
        "scope": "Combined prediction regression test.",
    },
    "45": {
        "status": "NOT_STARTED",
        "scope": "No numbered 45 script exists in the current project.",
    },
    "46_extract_categorical_values.py": {
        "status": "COMPLETED",
        "scope": "Categorical preprocessing extraction.",
    },
    "47_extract_model_preprocessing.py": {
        "status": "COMPLETED",
        "scope": "Model preprocessing extraction.",
    },
    "48_extract_numeric_feature_statistics.py": {
        "status": "COMPLETED",
        "scope": "Numeric feature statistics extraction.",
    },
    "49_verify_model_output_labels.py": {
        "status": "COMPLETED",
        "scope": "Model output label verification.",
    },
    "49B_finalize_output_verification.py": {
        "status": "COMPLETED",
        "scope": "Output verification finalization.",
    },
    "50_audit_health_target_leakage.py": {
        "status": "COMPLETED",
        "scope": "Health target leakage audit.",
    },
    "51_extract_feature_formulas.py": {
        "status": "COMPLETED",
        "scope": "Historical feature formula and availability extraction.",
    },
    "52_generate_api_response_examples.py": {
        "status": "COMPLETED",
        "scope": "Existing API response example generation.",
    },
    "53_validate_research_api_security.py": {
        "status": "COMPLETED",
        "scope": "Research API security validation.",
    },
    "53B_verify_disabled_valid_key.py": {
        "status": "COMPLETED",
        "scope": "Disabled-mode valid-key verification.",
    },
    "53C_validate_middleware_security.py": {
        "status": "COMPLETED",
        "scope": "Middleware security validation.",
    },
    "53D_validate_error_privacy.py": {
        "status": "COMPLETED",
        "scope": "Error privacy validation.",
    },
    "54": {
        "status": "NOT_STARTED",
        "scope": "No numbered 54 script exists in the current project.",
    },
}


def git_status():
    result = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--short"],
        check=True,
        capture_output=True,
        text=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def inventory_python_files():
    files = []
    for path in (ROOT / "src").glob("*.py"):
        files.append(
            {
                "path": str(path.relative_to(ROOT)),
                "size_bytes": path.stat().st_size,
            }
        )
    for path in (ROOT / "recommendation_engine").glob("*.py"):
        files.append(
            {
                "path": str(path.relative_to(ROOT)),
                "size_bytes": path.stat().st_size,
            }
        )
    return sorted(files, key=lambda item: item["path"])


def module_audit():
    modules = []
    for name, details in MODULE_STATUSES.items():
        modules.append(
            {
                "module": name,
                "status": details["status"],
                "scope": details["scope"],
            }
        )
    return modules


def build_report():
    return {
        "project": "NutriCare AI",
        "step": "Project Audit",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "git_status": git_status(),
        "python_inventory": inventory_python_files(),
        "modules": module_audit(),
        "summary": {
            "completed": sum(
                item["status"] == "COMPLETED" for item in module_audit()
            ),
            "partially_completed": sum(
                item["status"] == "PARTIALLY_COMPLETED"
                for item in module_audit()
            ),
            "not_started": sum(
                item["status"] == "NOT_STARTED" for item in module_audit()
            ),
        },
        "important_findings": [
            "Existing numbered modules 31-39 are research/prototype implementations.",
            "Clinical release flags remain disabled in the existing recommendation modules.",
            "The current nutrition records are candidates and are not clinically verified.",
            "The MedlinePlus XML has a leading newline before its XML declaration.",
            "The project contains untracked dataset, recommendation, deployment and report files.",
            "The existing ML API and model artifacts are preserved by the current Git changes.",
        ],
    }


def write_markdown(report):
    lines = [
        "# NutriCare AI Project Audit",
        "",
        f"Generated: `{report['timestamp']}`",
        "",
        "## Module Status",
        "",
        "| Module | Status | Scope |",
        "|---|---|---|",
    ]
    for module in report["modules"]:
        lines.append(
            f"| `{module['module']}` | {module['status']} | {module['scope']} |"
        )

    lines.extend(
        [
            "",
            "## Important Findings",
            "",
        ]
    )
    for finding in report["important_findings"]:
        lines.append(f"- {finding}")

    lines.extend(
        [
            "",
            "## Git Status",
            "",
        ]
    )
    for line in report["git_status"]:
        lines.append(f"- `{line}`")

    (REPORT_DIR / "00_project_audit.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def main():
    report = build_report()
    (REPORT_DIR / "00_project_audit.json").write_text(
        json.dumps(report, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    write_markdown(report)
    print("Audit reports generated.")


if __name__ == "__main__":
    main()
