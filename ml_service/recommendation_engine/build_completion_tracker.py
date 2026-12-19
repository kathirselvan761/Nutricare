import json

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "recommendation"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


PHASES = [
    {
        "phase_number": 1,
        "phase_name": "Project Audit and Recovery",
        "status": "COMPLETED",
        "completed": ["Audit reports generated", "Git changes preserved"],
        "files": [
            "reports/recommendation/00_project_audit.json",
            "reports/recommendation/00_project_audit.md",
        ],
        "remaining": [],
    },
    {
        "phase_number": 2,
        "phase_name": "INDB Reference Resolution",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Resolved ingredient references against US/UK composition tables",
            "Quarantined unresolved ingredient rows",
            "Preserved 1,014 recipe-level nutrition records",
        ],
        "files": [
            "recommendation_engine/resolve_indb_references.py",
            "reports/recommendation/indb_reference_audit.json",
            "reports/recommendation/indb_reference_resolution_report.json",
        ],
        "remaining": [
            "Original source composition mapping remains incomplete for 140 ingredient codes.",
        ],
    },
    {
        "phase_number": 3,
        "phase_name": "USDA Foundation Nutrient ID 2066",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Quarantined 30 nutrient ID 2066 records",
            "Preserved 189,206 valid nutrient records",
            "Separated 498 Foundation food records from supporting records",
        ],
        "files": [
            "recommendation_engine/resolve_usda_nutrient_references.py",
            "reports/recommendation/usda_nutrient_reference_audit.json",
            "reports/recommendation/usda_reference_resolution_report.json",
        ],
        "remaining": [
            "Authoritative metadata for nutrient ID 2066 was not found in supplied files.",
        ],
    },
    {
        "phase_number": 4,
        "phase_name": "Dataset Cleaning",
        "status": "COMPLETED",
        "completed": [
            "Cleaned INDB, USDA Foundation, USDA SR Legacy and MedlinePlus inputs",
            "Preserved source files",
        ],
        "files": [
            "recommendation_engine/dataset_cleaning.py",
            "reports/recommendation/dataset_cleaning_report.json",
        ],
        "remaining": [],
    },
    {
        "phase_number": 5,
        "phase_name": "Unified Food Nutrition Database",
        "status": "COMPLETED",
        "completed": [
            "Built 1,512-record research catalogue",
            "Created aliases, ingredients, serving sizes and quarantine outputs",
            "Created CSV and Parquet outputs",
        ],
        "files": [
            "recommendation_engine/nutrition_database_builder.py",
            "data/processed/recommendation/unified_food_nutrition.csv",
            "data/processed/recommendation/food_nutrition.parquet",
        ],
        "remaining": [
            "Clinical nutrition verification and source-license review remain required.",
        ],
    },
    {
        "phase_number": 6,
        "phase_name": "Disease Knowledge Base",
        "status": "COMPLETED",
        "completed": [
            "Built 13-condition MedlinePlus knowledge base",
            "Created aliases and verification report",
        ],
        "files": [
            "recommendation_engine/build_disease_knowledge.py",
            "recommendation_engine/knowledge_base/disease_information.json",
            "recommendation_engine/knowledge_base/disease_aliases.json",
        ],
        "remaining": [
            "Structured causes, risks and symptoms require further source extraction.",
        ],
    },
    {
        "phase_number": 7,
        "phase_name": "Disease Nutrition Rules",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Created explicit synthetic test rule infrastructure",
            "Created conservative conflict and missing-context review behavior",
        ],
        "files": [
            "recommendation_engine/build_disease_rules.py",
            "recommendation_engine/disease_rule_engine.py",
            "recommendation_engine/knowledge_base/disease_nutrition_rules.json",
        ],
        "remaining": [
            "No verified clinical thresholds or authoritative guideline evidence were added.",
        ],
    },
    {
        "phase_number": 8,
        "phase_name": "Patient Profile Processing",
        "status": "COMPLETED",
        "completed": [
            "Implemented profile validation and BMI calculation",
            "Returned missing-information flags",
        ],
        "files": [
            "recommendation_engine/patient_profile.py",
            "recommendation_engine/tests/test_patient_profile.py",
        ],
        "remaining": [],
    },
    {
        "phase_number": 9,
        "phase_name": "Current Food Structure Analysis",
        "status": "COMPLETED",
        "completed": [
            "Implemented exact, normalized, alias and fuzzy candidate matching",
            "Implemented portion conversion and nutrient calculation",
            "Implemented partial and complete analysis statuses",
        ],
        "files": [
            "recommendation_engine/current_food_analysis.py",
            "recommendation_engine/food_matching.py",
            "recommendation_engine/portion_conversion.py",
            "recommendation_engine/nutrient_calculation.py",
        ],
        "remaining": [],
    },
    {
        "phase_number": 10,
        "phase_name": "Personalized Food Recommendation",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Implemented safety-first candidate filtering",
            "Implemented transparent research ranking",
            "Implemented substitutions and structured insufficient-evidence responses",
        ],
        "files": [
            "recommendation_engine/food_recommendation.py",
            "recommendation_engine/recommendation_ranker.py",
            "recommendation_engine/safety_filter.py",
            "recommendation_engine/food_substitution.py",
        ],
        "remaining": [
            "Clinical suitability and authoritative rule thresholds remain unavailable.",
        ],
    },
    {
        "phase_number": 11,
        "phase_name": "Current Food Modification",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Generated substitution candidates and review statuses",
        ],
        "files": [
            "recommendation_engine/food_substitution.py",
        ],
        "remaining": [
            "Evidence-grounded modification actions require clinical review.",
        ],
    },
    {
        "phase_number": 12,
        "phase_name": "Daily and Weekly Meal Plans",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Implemented research daily and seven-day plans",
            "Implemented safety validation",
        ],
        "files": [
            "recommendation_engine/meal_plan_generator.py",
            "recommendation_engine/weekly_meal_planner.py",
            "recommendation_engine/meal_plan_validator.py",
        ],
        "remaining": [
            "Clinical nutrient targets and evidence-grounded meal plans remain unavailable.",
        ],
    },
    {
        "phase_number": 13,
        "phase_name": "Disease and Nutrition Explanations",
        "status": "COMPLETED",
        "completed": [
            "Implemented source-grounded disease explanations",
            "Separated general knowledge, patient observations and uncertainty",
        ],
        "files": [
            "recommendation_engine/explanation_engine.py",
            "recommendation_engine/disease_explanation.py",
            "recommendation_engine/nutrition_explanation.py",
        ],
        "remaining": [],
    },
    {
        "phase_number": 14,
        "phase_name": "Medical Nutrition Chatbot",
        "status": "COMPLETED",
        "completed": [
            "Implemented local retrieval chatbot",
            "Implemented medication and urgent symptom safety",
        ],
        "files": [
            "recommendation_engine/chatbot_engine.py",
            "recommendation_engine/knowledge_retrieval.py",
            "recommendation_engine/chatbot_safety.py",
        ],
        "remaining": [],
    },
    {
        "phase_number": 15,
        "phase_name": "Dietary Adherence and Health Monitoring",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Implemented descriptive meal completion and BMI history",
            "Kept experimental ML predictions separate",
        ],
        "files": [
            "recommendation_engine/adherence_monitoring.py",
        ],
        "remaining": [
            "Backend persistence and notification integration remain external.",
        ],
    },
    {
        "phase_number": 16,
        "phase_name": "Existing ML Blocker Investigation",
        "status": "BLOCKED",
        "completed": [
            "Documented eight upstream feature blockers",
            "Documented improving-class limitation",
        ],
        "files": [
            "recommendation_engine/audit_ml_blockers.py",
            "reports/recommendation/ml_blocker_resolution.json",
        ],
        "remaining": [
            "Original formulas, independent chronological holdout and calibration evidence unavailable.",
        ],
    },
    {
        "phase_number": 17,
        "phase_name": "FastAPI Recommendation Service",
        "status": "COMPLETED",
        "completed": [
            "Implemented 13 recommendation routes",
            "Integrated router into deployment application",
            "Exposed Pydantic request schemas",
        ],
        "files": [
            "recommendation_engine/recommendation_api.py",
            "deployment/main.py",
        ],
        "remaining": [
            "Live deployment and patient-facing activation remain unauthorized.",
        ],
    },
    {
        "phase_number": 18,
        "phase_name": "API Security and Privacy",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Bearer authentication and research-mode gating",
            "Strict request schemas",
            "Privacy-safe existing middleware preserved",
        ],
        "files": [
            "recommendation_engine/recommendation_api.py",
            "deployment/security.py",
        ],
        "remaining": [
            "Dedicated recommendation rate-limit and request-size tests remain to be expanded.",
        ],
    },
    {
        "phase_number": 19,
        "phase_name": "Backend and Android Integration",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Created backend integration guide",
            "Created API request/response examples",
        ],
        "files": [
            "docs/backend_integration.md",
            "handover/NutriCare_AI_Handover/BACKEND_INTEGRATION.md",
        ],
        "remaining": [
            "Android and PostgreSQL integration require the external backend team.",
        ],
    },
    {
        "phase_number": 20,
        "phase_name": "Automated Testing",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "21 focused unit tests passed",
            "Compiled changed Python modules",
        ],
        "files": [
            "recommendation_engine/tests/",
        ],
        "remaining": [
            "Full security, dataset and API regression suites remain to be expanded.",
        ],
    },
    {
        "phase_number": 21,
        "phase_name": "End-to-End Synthetic Testing",
        "status": "COMPLETED",
        "completed": [
            "Executed 14 synthetic fixtures",
            "Generated actual complete, recommendation, meal-plan, explanation and blocked outputs",
        ],
        "files": [
            "recommendation_engine/run_end_to_end.py",
            "reports/recommendation/end_to_end_test_results.json",
            "reports/recommendation/complete_analysis_response.json",
        ],
        "remaining": [],
    },
    {
        "phase_number": 22,
        "phase_name": "Performance and Reliability",
        "status": "COMPLETED",
        "completed": [
            "Measured local dataset loading, search, calculation, recommendation, meal-plan, chatbot and startup",
        ],
        "files": [
            "recommendation_engine/performance_benchmark.py",
            "reports/recommendation/performance_benchmark.json",
        ],
        "remaining": [],
    },
    {
        "phase_number": 23,
        "phase_name": "Technical Documentation",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Created technical, backend and deployment documentation",
        ],
        "files": [
            "docs/technical_documentation.md",
            "docs/backend_integration.md",
            "docs/deployment_guide.md",
        ],
        "remaining": [
            "ER and data-flow diagrams remain incomplete.",
        ],
    },
    {
        "phase_number": 24,
        "phase_name": "Deployment Preparation",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Verified local application startup and recommendation routes",
            "Verified model artifact hashes",
        ],
        "files": [
            "docs/deployment_guide.md",
            "reports/recommendation/model_integrity_verification.json",
        ],
        "remaining": [
            "Live Render deployment remains unauthorized.",
        ],
    },
    {
        "phase_number": 25,
        "phase_name": "Final Backend Handover",
        "status": "PARTIALLY_COMPLETED",
        "completed": [
            "Created secret-reviewed handover directory",
            "Created final handover ZIP",
        ],
        "files": [
            "handover/NutriCare_AI_Handover/",
            "handover/NutriCare_AI_Handover.zip",
        ],
        "remaining": [
            "Final manifest and checksum generation remain.",
        ],
    },
]


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )


def main():
    report = {
        "project": "NutriCare AI",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "phases": PHASES,
        "test_summary": {
            "total_executed": 21,
            "passed": 21,
            "failed": 0,
            "skipped": 0,
            "blocked": 0,
        },
        "readiness": {
            "local_software_implementation": "PARTIAL",
            "research_prototype_readiness": "PARTIAL",
            "dataset_integrity": "REVIEW_REQUIRED",
            "nutrition_database_readiness": "RESEARCH_CANDIDATE",
            "clinical_evidence_readiness": "NOT_APPROVED",
            "backend_integration_readiness": "PARTIAL",
            "clinical_validation_readiness": "NOT_APPROVED",
            "production_deployment_readiness": "NOT_APPROVED",
        },
        "external_blockers": [
            "Original INDB ingredient composition mapping remains incomplete.",
            "USDA nutrient ID 2066 authoritative metadata unavailable.",
            "Clinical nutrition thresholds require qualified review.",
            "Original ML upstream formulas and independent holdout unavailable.",
        ],
    }
    write_json(
        REPORT_DIR / "project_completion_tracker.json",
        report,
    )

    lines = [
        "# NutriCare AI Project Completion Tracker",
        "",
        f"Generated: `{report['timestamp']}`",
        "",
        "| Phase | Status | Remaining |",
        "|---|---|---|",
    ]
    for phase in PHASES:
        remaining = "; ".join(phase["remaining"]) or "None"
        lines.append(
            f"| {phase['phase_number']}. {phase['phase_name']} "
            f"| {phase['status']} | {remaining} |"
        )
    lines.extend(["", "## Readiness", ""])
    for name, status in report["readiness"].items():
        lines.append(f"- **{name}**: {status}")
    lines.extend(["", "## Test Summary", ""])
    for name, value in report["test_summary"].items():
        lines.append(f"- **{name}**: {value}")

    (REPORT_DIR / "project_completion_tracker.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    print("Detailed completion tracker generated.")


if __name__ == "__main__":
    main()
