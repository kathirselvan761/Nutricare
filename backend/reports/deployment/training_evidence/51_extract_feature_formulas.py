
# ================================================================
# NUTRICARE AI
# STEP 51 - FEATURE FORMULA AND UNIT EXTRACTION
# ================================================================

import json
import hashlib
import traceback
from pathlib import Path
from datetime import datetime, timezone

import joblib
import pandas as pd


# ================================================================
# 1. CONFIGURATION
# ================================================================

BASE_DIR = Path(__file__).resolve().parents[1]

SOURCE_DIR = BASE_DIR / "src"

MODEL_DIR = BASE_DIR / "models" / "optimized"

SPLIT_DIR = BASE_DIR / "data" / "splits"

REPORT_DIR = (
    BASE_DIR / "reports" / "deployment"
    / "feature_engineering"
)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

SOURCE_FILES = [
    "06_prepare_patient_features.py",
    "10_prepare_weekly_nutrition.py",
    "11_prepare_health_outcomes.py",
    "12_patient_feature_engineering.py",
    "13_food_feature_engineering.py",
    "14_compliance_feature_engineering.py",
    "15_health_feature_engineering.py",
]

MODELS = {
    "food_recommendation": {
        "folder": "model1_food",
        "file": "food_recommendation_model.joblib",
        "expected_count": 28,
    },
    "dietary_compliance": {
        "folder": "model2_compliance",
        "file": "dietary_compliance_model.joblib",
        "expected_count": 8,
    },
    "health_trend": {
        "folder": "model3_health",
        "file": "health_trend_model.joblib",
        "expected_count": 14,
    },
}

VERIFIED = "SOURCE_TRANSFORMATION_VERIFIED"

IMPORTED = "UPSTREAM_FORMULA_UNAVAILABLE"

PASSTHROUGH = "SOURCE_FIELD_MAPPING_VERIFIED"

PARTIAL = "TRANSFORMATION_VERIFIED_UPSTREAM_PENDING"

GENERATED_AT = datetime.now(
    timezone.utc
).isoformat()


# ================================================================
# 2. UTILITIES
# ================================================================

def sha256_file(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(block)

    return digest.hexdigest()


def require(condition, message):

    if not condition:
        raise ValueError(message)


def save_json(filename, data):

    path = REPORT_DIR / filename

    with open(path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )

    print("Report saved:", path)


def feature(
    formula,
    unit,
    source,
    status=VERIFIED,
    valid_range=None,
    missing_policy=None,
    availability=None,
    notes=None,
):

    return {
        "formula": formula,
        "unit": unit,
        "source_file": source,
        "verification_status": status,
        "source_supported_range": valid_range,
        "missing_policy": missing_policy,
        "availability_rule": availability,
        "notes": notes,
        "clinical_range_verified": False,
    }


# ================================================================
# 3. FOOD MODEL FEATURE DEFINITIONS
# ================================================================

def food_definitions():

    patient_source = (
        "12_patient_feature_engineering.py"
    )

    food_source = (
        "13_food_feature_engineering.py"
    )

    definitions = {}

    definitions["age"] = feature(
        formula=(
            "Numeric age from prepared user profile. "
            "Nonpositive age becomes missing."
        ),
        unit="years",
        source="06_prepare_patient_features.py",
        status=PASSTHROUGH,
        missing_policy="Preserve missing numeric value.",
        availability="Known before interaction.",
    )

    definitions["calculated_bmi"] = feature(
        formula=(
            "round(weight_kg / "
            "(height_cm / 100) ** 2, 2)"
        ),
        unit="kg/m^2",
        source=patient_source,
        missing_policy=(
            "Missing if height or weight is "
            "missing or nonpositive."
        ),
        availability=(
            "Use measurements available at "
            "the interaction cutoff."
        ),
    )

    definitions["condition_status_unknown"] = feature(
        formula=(
            "Normalize condition text by trimming "
            "and lowercasing; replace missing with "
            "'unknown'. Return 1 if entire text "
            "is unknown, empty, nan or null; "
            "otherwise return 0."
        ),
        unit="binary",
        source=patient_source,
        valid_range=[0, 1],
        availability="Recorded condition history.",
    )

    conditions = [
        "hypertension",
        "type2_diabetes",
        "high_cholesterol",
        "prediabetes",
        "anemia",
        "obesity",
        "lactose_intolerance",
        "pcos",
        "ibs",
        "thyroid",
        "gluten_intolerance",
    ]

    for condition in conditions:

        definitions[f"has_{condition}"] = feature(
            formula=(
                f"1 if '{condition}' occurs as an "
                "exact trimmed token in the "
                "lowercase pipe-separated condition "
                "set; otherwise 0."
            ),
            unit="binary",
            source=patient_source,
            valid_range=[0, 1],
            missing_policy=(
                "Null when entire condition "
                "history is unknown."
            ),
            availability=(
                "Known recorded condition history."
            ),
            notes=(
                "A zero flag means not listed in "
                "the available condition history, "
                "not a confirmed medical exclusion."
            ),
        )

    definitions["recorded_condition_count"] = feature(
        formula=(
            "Sum the 11 supported condition flags "
            "with min_count=1."
        ),
        unit="count",
        source=patient_source,
        valid_range=[0, 11],
        missing_policy=(
            "Null if all condition flags are missing."
        ),
        notes=(
            "Counts supported conditions only."
        ),
    )

    for name, function in [
        ("hour_sin", "sin"),
        ("hour_cos", "cos"),
    ]:

        definitions[name] = feature(
            formula=(
                f"{function}(2 * pi * hour / 24), "
                "where hour is numeric "
                "context_time_of_day."
            ),
            unit="dimensionless",
            source=food_source,
            valid_range=[-1, 1],
            missing_policy=(
                "Null if hour is missing, "
                "nonnumeric or outside 0 to 23."
            ),
            availability=(
                "Interaction context available "
                "before prediction."
            ),
            notes=(
                "Do not substitute the UTC "
                "timestamp hour without verifying "
                "the original context convention."
            ),
        )

    patient_categories = [
        "gender",
        "activity_level",
        "fitness_goal",
        "dietary_restrictions",
        "allergies",
        "cuisine_preferences",
    ]

    for name in patient_categories:

        definitions[name] = feature(
            formula=(
                f"Read {name} from user profile; "
                "convert to string, trim, lowercase, "
                "replace empty or missing values "
                "with 'unknown'."
            ),
            unit="categorical",
            source=patient_source,
            status=PASSTHROUGH,
            missing_policy="Use 'unknown' as in source.",
            availability="Known user profile value.",
            notes=(
                "Use exact fitted encoder vocabulary. "
                "Do not invent or reorder compound "
                "categories without verification."
            ),
        )

    definitions["dish_name"] = feature(
        formula=(
            "Convert interaction dish name to "
            "string, trim and lowercase."
        ),
        unit="categorical",
        source=food_source,
        missing_policy=(
            "Original feature preparation excludes "
            "missing dish names."
        ),
        availability="Candidate dish before ordering.",
    )

    definitions["cuisine_type"] = feature(
        formula=(
            "Join normalized dish name to food "
            "catalogue. If multiple distinct "
            "nonmissing cuisine types exist for "
            "a dish, assign 'ambiguous'. "
            "Fill missing cuisine with 'unknown'."
        ),
        unit="categorical",
        source=food_source,
        availability="Food catalogue lookup.",
        notes=(
            "Catalogue matching does not verify "
            "nutrition or allergen safety."
        ),
    )

    for name in [
        "context_time_of_day",
        "context_day",
        "context_season",
    ]:

        definitions[name] = feature(
            formula=(
                f"Use original interaction field "
                f"{name}. Feature engineering "
                "preserves this context field."
            ),
            unit="categorical",
            source=food_source,
            status=PASSTHROUGH,
            availability="Known interaction context.",
            notes=(
                "Exact category encoding and original "
                "context-generation convention must "
                "match the fitted pipeline and dataset."
            ),
        )

    return definitions


# ================================================================
# 4. COMPLIANCE MODEL FEATURE DEFINITIONS
# ================================================================

def compliance_definitions():

    source = "14_compliance_feature_engineering.py"

    definitions = {}

    definitions["health_compliance_rate"] = feature(
        formula=(
            "Read existing health_compliance_rate "
            "from weekly dataset. Remove invalid "
            "values outside 0 to 1. Remove exact "
            "duplicate rows and average remaining "
            "records for each user and week."
        ),
        unit="fraction",
        source=source,
        status=PARTIAL,
        valid_range=[0, 1],
        missing_policy=(
            "Original feature preparation excludes "
            "missing or invalid current scores."
        ),
        availability="Completed current week.",
        notes=(
            "The original score-generation formula "
            "is not present in the supplied "
            "weekly preparation scripts."
        ),
    )

    definitions["previous_week_compliance"] = feature(
        formula=(
            "C[t-1] for the same user when "
            "week-start dates differ by exactly 7 days."
        ),
        unit="fraction",
        source=source,
        valid_range=[0, 1],
        missing_policy=(
            "Null when previous consecutive "
            "week is unavailable."
        ),
    )

    definitions["weekly_compliance_change"] = feature(
        formula="C[t] - C[t-1]",
        unit="fraction difference",
        source=source,
        valid_range=[-1, 1],
        missing_policy=(
            "Null when previous score is missing."
        ),
    )

    for window in [3, 4]:

        definitions[
            f"compliance_rolling_{window}weeks"
        ] = feature(
            formula=(
                f"Mean of current and previous "
                f"{window - 1} consecutive weekly "
                f"scores; window={window}, "
                f"min_periods={window}."
            ),
            unit="fraction",
            source=source,
            valid_range=[0, 1],
            missing_policy=(
                "Null if the complete consecutive "
                "window is unavailable."
            ),
        )

    definitions["compliance_std_4weeks"] = feature(
        formula=(
            "Sample standard deviation of four "
            "consecutive weekly scores including "
            "current week: sqrt(sum((Ci-mean)^2)/3). "
            "Pandas rolling std uses ddof=1."
        ),
        unit="fraction",
        source=source,
        missing_policy=(
            "Null when four consecutive "
            "scores are unavailable."
        ),
    )

    definitions["month"] = feature(
        formula=(
            "Calendar month of normalized "
            "week_start_date."
        ),
        unit="calendar month",
        source=source,
        valid_range=[1, 12],
    )

    definitions["week_of_year"] = feature(
        formula=(
            "ISO calendar week of normalized "
            "week_start_date."
        ),
        unit="ISO week",
        source=source,
        valid_range=[1, 53],
        notes=(
            "Training observations may not "
            "include ISO week 53."
        ),
    )

    return definitions


# ================================================================
# 5. HEALTH MODEL FEATURE DEFINITIONS
# ================================================================

def health_definitions():

    source = "15_health_feature_engineering.py"

    definitions = {}

    imported_features = {
        "current_bmi": "kg/m^2 (semantic unit)",
        "bmi_change": "BMI change; exact basis unverified",
        "condition_severity_change": "score difference",
        "nutritional_gap_score": "dataset score",
        "compliance_rate": "fraction",
        "compliance_improvement": (
            "compliance change; exact basis unverified"
        ),
    }

    for name, unit in imported_features.items():

        definitions[name] = feature(
            formula=(
                f"Import existing quarterly "
                f"{name}; convert to numeric "
                "and replace nonfinite values "
                "with missing."
            ),
            unit=unit,
            source=source,
            status=IMPORTED,
            missing_policy=(
                "Preserve missing values for "
                "the fitted preprocessing pipeline."
            ),
            availability=(
                "Must be available after current "
                "quarter closes; actual upstream "
                "availability not verified."
            ),
            notes=(
                "Original dataset-generation "
                "formula is unavailable in "
                "the supplied preparation code."
            ),
        )

    definitions["current_bmi"]["formula"] += (
        " Nonpositive values become missing."
    )

    definitions["compliance_rate"]["formula"] += (
        " Values outside 0 to 1 become missing."
    )

    definitions["compliance_rate"][
        "source_supported_range"
    ] = [0, 1]

    definitions["health_trend"] = feature(
        formula=(
            "Read existing current-quarter "
            "health_trend; trim and lowercase."
        ),
        unit="categorical",
        source=source,
        status=IMPORTED,
        missing_policy=(
            "Missing current labels are excluded "
            "in original feature preparation."
        ),
        availability=(
            "Observed current-quarter label "
            "available before next-quarter forecast."
        ),
        notes=(
            "Allowed labels: declining, improving, "
            "stable. Original label-generation "
            "criteria are unavailable."
        ),
    )

    definitions["previous_quarter_bmi"] = feature(
        formula=(
            "Current BMI from immediately previous "
            "calendar quarter for same user."
        ),
        unit="kg/m^2",
        source=source,
        missing_policy=(
            "Null if previous consecutive quarter "
            "or its BMI is missing."
        ),
    )

    definitions["previous_quarter_compliance"] = feature(
        formula=(
            "Compliance rate from immediately "
            "previous calendar quarter for same user."
        ),
        unit="fraction",
        source=source,
        valid_range=[0, 1],
        missing_policy=(
            "Null if previous consecutive quarter "
            "or its score is missing."
        ),
    )

    definitions["quarterly_bmi_difference"] = feature(
        formula=(
            "current_bmi - previous_quarter_bmi"
        ),
        unit="kg/m^2 difference",
        source=source,
        missing_policy=(
            "Null if either operand is missing."
        ),
    )

    definitions[
        "quarterly_compliance_difference"
    ] = feature(
        formula=(
            "compliance_rate - "
            "previous_quarter_compliance"
        ),
        unit="fraction difference",
        source=source,
        valid_range=[-1, 1],
        missing_policy=(
            "Null if either operand is missing."
        ),
    )

    definitions["bmi_rolling_2quarters"] = feature(
        formula=(
            "(current_bmi + previous_quarter_bmi) / 2"
        ),
        unit="kg/m^2",
        source=source,
        missing_policy=(
            "Requires two consecutive quarters "
            "with nonmissing BMI values."
        ),
    )

    definitions[
        "compliance_rolling_2quarters"
    ] = feature(
        formula=(
            "(compliance_rate + "
            "previous_quarter_compliance) / 2"
        ),
        unit="fraction",
        source=source,
        valid_range=[0, 1],
        missing_policy=(
            "Requires two consecutive quarters "
            "with nonmissing compliance values."
        ),
    )

    definitions["quarter"] = feature(
        formula=(
            "Read calendar quarter; remove "
            "optional Q prefix and convert "
            "to integer 1, 2, 3 or 4."
        ),
        unit="calendar quarter",
        source=source,
        valid_range=[1, 4],
    )

    return definitions


# ================================================================
# 6. SOURCE EVIDENCE EXTRACTION
# ================================================================

def extract_source_evidence():

    evidence = {}

    keywords = [
        "calculated_bmi",
        "bmi_calculated",
        "condition_status_unknown",
        "recorded_condition_count",
        "condition_sets",
        "hour_sin",
        "hour_cos",
        "context_time_of_day",
        "cuisine_type",
        "health_compliance_rate",
        "previous_week_compliance",
        "weekly_compliance_change",
        "rolling(",
        ".std()",
        ".isocalendar()",
        "target_gap_days",
        "previous_gap",
        "current_bmi",
        "bmi_change",
        "condition_severity_change",
        "nutritional_gap_score",
        "compliance_improvement",
        "health_trend",
        "quarter_index",
        "previous_quarter",
        "quarterly_",
        "shift(",
    ]

    for filename in SOURCE_FILES:

        path = SOURCE_DIR / filename

        require(
            path.is_file(),
            f"Missing source file: {filename}",
        )

        lines = path.read_text(
            encoding="utf-8-sig"
        ).splitlines()

        matches = []

        for index, line in enumerate(lines):

            if not any(
                keyword in line
                for keyword in keywords
            ):
                continue

            start = max(0, index - 2)
            end = min(len(lines), index + 5)

            matches.append({
                "line_number": index + 1,
                "matched_line": line.strip(),
                "context": [
                    {
                        "line": pos + 1,
                        "code": lines[pos],
                    }
                    for pos in range(start, end)
                ],
            })

        evidence[filename] = {
            "sha256": sha256_file(path),
            "matched_lines": len(matches),
            "evidence": matches,
        }

        print(
            f"{filename}: "
            f"{len(matches)} evidence matches"
        )

    return evidence


# ================================================================
# 7. TRAINING STATISTICS
# ================================================================

def observed_statistics(series, numeric):

    if numeric:

        values = pd.to_numeric(
            series,
            errors="raise",
        ).dropna()

        if values.empty:

            return {
                "minimum": None,
                "maximum": None,
                "median": None,
                "missing_count": int(
                    series.isna().sum()
                ),
            }

        return {
            "minimum": float(values.min()),
            "maximum": float(values.max()),
            "median": float(values.median()),
            "missing_count": int(
                series.isna().sum()
            ),
        }

    return {
        "observed_unique_count": int(
            series.nunique(dropna=True)
        ),
        "missing_count": int(
            series.isna().sum()
        ),
    }


# ================================================================
# 8. VERIFY FEATURE COVERAGE
# ================================================================

def audit_model(
    model_name,
    config,
    definitions,
):

    print("\n" + "=" * 65)
    print("MODEL:", model_name.upper())
    print("=" * 65)

    folder = MODEL_DIR / config["folder"]

    model_path = folder / config["file"]

    metadata_path = folder / "model_metadata.json"

    train_path = (
        SPLIT_DIR / config["folder"] / "train.csv"
    )

    with open(
        metadata_path,
        encoding="utf-8",
    ) as file:

        metadata = json.load(file)

    # Load trusted local model artifacts only.

    model = joblib.load(model_path)

    features = list(model.feature_names_in_)

    require(
        features == metadata["feature_columns"],
        f"{model_name}: fitted feature mismatch",
    )

    require(
        len(features) == config["expected_count"],
        f"{model_name}: incorrect feature count",
    )

    require(
        len(features) == len(set(features)),
        f"{model_name}: duplicate input features",
    )

    missing = set(features) - set(definitions)

    unexpected = set(definitions) - set(features)

    require(
        not missing and not unexpected,
        f"{model_name}: missing={missing}; "
        f"unexpected={unexpected}",
    )

    numeric_features = set(
        metadata["numeric_features"]
    )

    categorical_features = set(
        metadata["categorical_features"]
    )

    require(
        numeric_features | categorical_features
        == set(features),
        "Feature type coverage mismatch",
    )

    require(
        not numeric_features & categorical_features,
        "Overlapping feature types",
    )

    train = pd.read_csv(
        train_path,
        usecols=features,
        low_memory=False,
    )

    require(
        len(train) == metadata["training_rows"],
        f"{model_name}: training row mismatch",
    )

    ordered_definitions = {}

    for index, name in enumerate(features, 1):

        definition = definitions[name].copy()

        numeric = name in numeric_features

        definition["feature_position"] = index

        definition["feature_type"] = (
            "numeric" if numeric else "categorical"
        )

        definition["observed_training_statistics"] = (
            observed_statistics(
                train[name],
                numeric,
            )
        )

        definition["observed_range_is_clinical"] = False

        definition["external_preprocessing_required"] = (
            "Construct raw model feature only. "
            "Do not repeat fitted imputation or "
            "one-hot encoding."
        )

        ordered_definitions[name] = definition

        print(
            f"{index:02d}. {name}: "
            f"{definition['verification_status']}"
        )

    unresolved = [
        name
        for name, definition
        in ordered_definitions.items()
        if definition["verification_status"]
        in [IMPORTED, PARTIAL]
    ]

    return {
        "model": model_name,
        "feature_count": len(features),
        "numeric_feature_count": len(numeric_features),
        "categorical_feature_count": len(
            categorical_features
        ),
        "training_rows": len(train),
        "feature_order": features,
        "features": ordered_definitions,
        "unresolved_upstream_features": unresolved,
        "feature_coverage": "PASS",
        "clinical_use_allowed": False,
    }


# ================================================================
# 9. HISTORICAL CALCULATION CONTRACT
# ================================================================

def historical_contract():

    return {
        "weekly": {
            "group_key": "user_id",
            "time_key": "week_start_date",
            "consecutive_gap_days": 7,
            "duplicate_resolution": (
                "Remove exact duplicates, then "
                "average remaining valid scores "
                "for the same user-week."
            ),
            "history_window_includes_current": True,
            "rolling_3_min_periods": 3,
            "rolling_4_min_periods": 4,
            "rolling_std_ddof": 1,
            "missing_history": None,
            "target": (
                "Compliance score of next "
                "consecutive week."
            ),
            "forecast_cutoff": (
                "After current weekly observations "
                "are completed and available."
            ),
        },
        "quarterly": {
            "group_key": "user_id",
            "quarter_index_formula": (
                "year * 4 + quarter - 1"
            ),
            "quarter_start_month_formula": (
                "(quarter - 1) * 3 + 1"
            ),
            "consecutive_gap_quarters": 1,
            "duplicate_resolution": (
                "Remove exact duplicates. Exclude "
                "user-quarter groups with conflicting "
                "health values or labels. Consolidate "
                "equivalent records."
            ),
            "history_window_includes_current": True,
            "rolling_window": 2,
            "rolling_min_periods": 2,
            "missing_history": None,
            "target": (
                "Observed health trend of next "
                "consecutive quarter."
            ),
            "forecast_cutoff": (
                "After current quarterly observations "
                "are completed and available."
            ),
        },
        "general_rules": [
            "Never use future observations as inputs.",
            "Never connect history across gaps.",
            "Never replace missing history with zero.",
            "Never mix observations from different users.",
            "Do not repeat fitted model preprocessing.",
            "Do not fabricate unavailable upstream scores.",
        ],
    }


# ================================================================
# 10. FEATURE AVAILABILITY RULES
# ================================================================

def availability_contract():

    return {
        "food_recommendation": {
            "cutoff": "Before candidate food ordering.",
            "required_sources": [
                "Available user profile",
                "Candidate dish catalogue",
                "Interaction context",
            ],
            "profile_timestamp_verified": False,
            "clinical_food_suitability_verified": False,
        },
        "dietary_compliance": {
            "cutoff": "After current week completion.",
            "required_sources": [
                "Verified weekly compliance score",
                "Consecutive weekly history",
                "Week start date",
            ],
            "original_score_formula_verified": False,
        },
        "health_trend": {
            "cutoff": "After current quarter completion.",
            "required_sources": [
                "Current quarterly health observations",
                "Observed current health trend",
                "Consecutive quarterly history",
            ],
            "upstream_generation_verified": False,
            "full_leakage_clearance": False,
        },
        "backend_rules": [
            "Record observation and availability times.",
            "Reject future observations.",
            "Preserve null values where supported.",
            "Verify API null-handling separately.",
            "Use fitted categorical vocabulary.",
            "Do not expose research scores as diagnoses.",
            "Keep real patient predictions disabled.",
        ],
        "production_availability_verified": False,
        "clinical_use_allowed": False,
    }


# ================================================================
# 11. MAIN
# ================================================================

def main():

    print("=" * 65)
    print("NUTRICARE AI - STEP 51")
    print("FEATURE FORMULA AND UNIT EXTRACTION")
    print("=" * 65)

    protected_files = [
        SOURCE_DIR / name
        for name in SOURCE_FILES
    ]

    for config in MODELS.values():

        folder = MODEL_DIR / config["folder"]

        protected_files.extend([
            folder / config["file"],
            folder / "model_metadata.json",
            SPLIT_DIR / config["folder"] / "train.csv",
        ])

    before_hashes = {
        str(path.relative_to(BASE_DIR)):
            sha256_file(path)
        for path in protected_files
    }

    print("\nSOURCE CODE EVIDENCE")

    source_evidence = extract_source_evidence()

    definitions = {
        "food_recommendation": food_definitions(),
        "dietary_compliance": compliance_definitions(),
        "health_trend": health_definitions(),
    }

    results = {}

    for name, config in MODELS.items():

        results[name] = audit_model(
            name,
            config,
            definitions[name],
        )

    total_features = sum(
        result["feature_count"]
        for result in results.values()
    )

    total_numeric = sum(
        result["numeric_feature_count"]
        for result in results.values()
    )

    total_categorical = sum(
        result["categorical_feature_count"]
        for result in results.values()
    )

    require(
        total_features == 50,
        "Expected exactly 50 features",
    )

    require(
        total_numeric == 38
        and total_categorical == 12,
        "Unexpected feature type counts",
    )

    unresolved = []

    status_counts = {}

    units_and_ranges = {}

    for name, result in results.items():

        units_and_ranges[name] = {}

        for column, definition in (
            result["features"].items()
        ):

            status = definition[
                "verification_status"
            ]

            status_counts[status] = (
                status_counts.get(status, 0) + 1
            )

            if status in [IMPORTED, PARTIAL]:

                unresolved.append({
                    "model": name,
                    "feature": column,
                    "status": status,
                    "reason": definition["notes"],
                })

            units_and_ranges[name][column] = {
                "unit": definition["unit"],
                "feature_type": definition[
                    "feature_type"
                ],
                "source_supported_range": definition[
                    "source_supported_range"
                ],
                "observed_training_statistics":
                    definition[
                        "observed_training_statistics"
                    ],
                "clinical_range_verified": False,
            }

    after_hashes = {
        str(path.relative_to(BASE_DIR)):
            sha256_file(path)
        for path in protected_files
    }

    unchanged = before_hashes == after_hashes

    require(
        unchanged,
        "Protected files changed during extraction",
    )

    status = (
        "FEATURE_COVERAGE_PASS"
        "_UPSTREAM_FORMULAS_PENDING"
        if unresolved
        else "FEATURE_COVERAGE_PASS"
    )

    summary = {
        "project": "NutriCare AI",
        "step": 51,
        "generated_at": GENERATED_AT,
        "status": status,
        "models_verified": len(results),
        "total_features": total_features,
        "numeric_features": total_numeric,
        "categorical_features": total_categorical,
        "feature_coverage": "PASS",
        "verification_status_counts": status_counts,
        "unresolved_upstream_count": len(unresolved),
        "unresolved_upstream_features": unresolved,
        "all_upstream_formulas_verified": (
            not unresolved
        ),
        "all_production_features_available": False,
        "full_leakage_clearance": False,
        "protected_files_unchanged": unchanged,
        "validation_dataset_read": False,
        "test_dataset_read": False,
        "model_retraining": False,
        "predictions_performed": False,
        "clinical_use_allowed": False,
    }

    save_json(
        "feature_formulas.json",
        {
            "project": "NutriCare AI",
            "step": 51,
            "status": status,
            "models": results,
            "source_evidence": source_evidence,
            "clinical_use_allowed": False,
        },
    )

    save_json(
        "feature_units_and_ranges.json",
        {
            "models": units_and_ranges,
            "observed_ranges_are_clinical_limits": False,
        },
    )

    save_json(
        "historical_feature_calculations.json",
        historical_contract(),
    )

    save_json(
        "feature_availability_rules.json",
        availability_contract(),
    )

    save_json(
        "feature_formula_summary.json",
        summary,
    )

    print("\n" + "=" * 65)
    print("FINAL FEATURE FORMULA SUMMARY")
    print("=" * 65)

    print("Models verified:", len(results))
    print("Total features:", total_features)
    print("Numeric features:", total_numeric)
    print("Categorical features:", total_categorical)

    print("\nVERIFICATION STATUS COUNTS")

    for name, count in status_counts.items():

        print(f"{name}: {count}")

    print("\nUNRESOLVED UPSTREAM FEATURES")

    for item in unresolved:

        print(
            f"{item['model']} -> "
            f"{item['feature']}"
        )

    print(
        "\nUnresolved upstream count:",
        len(unresolved),
    )

    print("Feature coverage: PASS")
    print("Protected files unchanged:", unchanged)
    print("Validation dataset read: False")
    print("Test dataset read: False")
    print("Model retraining: False")
    print("Clinical use allowed: False")

    print("\nSTEP 51 STATUS:", status)

    print(
        "NEXT STEP: ACTUAL API RESPONSE VERIFICATION"
    )

    print("=" * 65)


if __name__ == "__main__":

    try:

        main()

    except Exception as error:

        print("\nSTEP 51 EXECUTION FAILED")
        print(str(error))

        traceback.print_exc()

        save_json(
            "feature_formula_summary.json",
            {
                "project": "NutriCare AI",
                "step": 51,
                "status": "EXECUTION_FAILED",
                "error": str(error),
                "clinical_use_allowed": False,
            },
        )

        raise SystemExit(1)
