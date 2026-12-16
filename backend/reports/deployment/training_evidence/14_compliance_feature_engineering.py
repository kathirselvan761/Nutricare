
from pathlib import Path
import pandas as pd
import numpy as np

# =====================================================
# NUTRICARE AI
# STEP 7.3 - COMPLIANCE FEATURE ENGINEERING
# UPDATED VERSION - DUPLICATE USER-WEEK HANDLING
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "data" / "ml_ready"
FEATURE_DIR = BASE_DIR / "data" / "features"
REPORT_DIR = BASE_DIR / "reports" / "features"

FEATURE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILE = INPUT_DIR / "weekly_nutrition.csv"

TARGET = "health_compliance_rate"

print("=" * 65)
print("NUTRICARE AI - COMPLIANCE FEATURE ENGINEERING")
print("UPDATED VERSION - DUPLICATE HANDLING")
print("=" * 65)

# =====================================================
# 1. LOAD DATASET
# =====================================================

df = pd.read_csv(
    INPUT_FILE,
    dtype={"user_id": "string"},
    low_memory=False
)

original_rows = len(df)

print("\nOriginal rows:", original_rows)
print("Original columns:", len(df.columns))

# =====================================================
# 2. VERIFY REQUIRED COLUMNS
# =====================================================

required_columns = [
    "user_id",
    "week_start_date",
    TARGET
]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )

print("\nRequired column verification: SUCCESS")

# =====================================================
# 3. STANDARDIZE USER IDS AND DATES
# =====================================================

df["user_id"] = (
    df["user_id"]
    .str.strip()
    .replace("", pd.NA)
)

df["week_timestamp"] = pd.to_datetime(
    df["week_start_date"],
    errors="coerce"
).dt.normalize()

df[TARGET] = pd.to_numeric(
    df[TARGET],
    errors="coerce"
)

# =====================================================
# 4. REMOVE INVALID RECORDS
# =====================================================

before_validation = len(df)

df = df.dropna(
    subset=[
        "user_id",
        "week_timestamp",
        TARGET
    ]
).copy()

df = df[
    df[TARGET].between(0, 1)
].copy()

invalid_rows = before_validation - len(df)

print("\nINVALID RECORD CHECK")
print("Invalid records excluded:", invalid_rows)

# =====================================================
# 5. REMOVE EXACT DUPLICATE ROWS
# =====================================================

before_exact = len(df)

df = df.drop_duplicates().copy()

exact_duplicates_removed = (
    before_exact - len(df)
)

print("\nEXACT DUPLICATE CHECK")

print(
    "Exact duplicates removed:",
    exact_duplicates_removed
)

# =====================================================
# 6. IDENTIFY NUMERIC NUTRITION FEATURES
# =====================================================

candidate_columns = [
    "avg_stress_level",
    "meals_logged",
    "meals_ordered",
    "meals_cooked",
    "avg_calories",
    "avg_gi",
    "avg_protein_g",
    "avg_carbs_g",
    "avg_fat_g",
    "avg_fiber_g",
    "protein_gap_g",
    "carb_gap_g",
    "fat_gap_g",
    "fiber_gap_g"
]

numeric_columns = []

for col in candidate_columns:

    if col in df.columns:

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        ).replace(
            [np.inf, -np.inf],
            np.nan
        )

        numeric_columns.append(col)

# =====================================================
# 7. IDENTIFY CONFLICTING USER-WEEK RECORDS
# =====================================================

key_columns = [
    "user_id",
    "week_timestamp"
]

duplicate_mask = df.duplicated(
    subset=key_columns,
    keep=False
)

duplicate_records = df.loc[
    duplicate_mask
].copy()

duplicate_record_count = len(
    duplicate_records
)

duplicate_group_count = (
    duplicate_records[key_columns]
    .drop_duplicates()
    .shape[0]
)

duplicate_records.to_csv(
    REPORT_DIR / "duplicate_user_weeks.csv",
    index=False
)

print("\nUSER-WEEK DUPLICATE CHECK")

print(
    "Records in duplicate groups:",
    duplicate_record_count
)

print(
    "Duplicate user-week groups:",
    duplicate_group_count
)

# =====================================================
# 8. CREATE DUPLICATE CONFLICT REPORT
# =====================================================

conflict_report = (
    duplicate_records
    .groupby(key_columns)[TARGET]
    .agg(
        record_count="size",
        minimum_compliance="min",
        maximum_compliance="max",
        average_compliance="mean"
    )
    .reset_index()
)

conflict_report["compliance_difference"] = (
    conflict_report["maximum_compliance"]
    - conflict_report["minimum_compliance"]
)

conflict_report.to_csv(
    REPORT_DIR /
    "duplicate_week_conflict_summary.csv",
    index=False
)

# =====================================================
# 9. AGGREGATE DUPLICATE USER-WEEK RECORDS
# =====================================================

before_aggregation = len(df)

# Use mean instead of sum because the rows
# may describe overlapping weekly observations.

aggregation_rules = {
    TARGET: "mean"
}

for col in numeric_columns:
    aggregation_rules[col] = "mean"

df = (
    df.groupby(
        key_columns,
        as_index=False
    )
    .agg(aggregation_rules)
)

aggregation_rows_removed = (
    before_aggregation - len(df)
)

print("\nDUPLICATE RESOLUTION")

print(
    "Rows before aggregation:",
    before_aggregation
)

print(
    "Rows after aggregation:",
    len(df)
)

print(
    "Extra user-week rows consolidated:",
    aggregation_rows_removed
)

# =====================================================
# 10. VERIFY DUPLICATE RESOLUTION
# =====================================================

remaining_duplicates = int(
    df.duplicated(
        subset=key_columns
    ).sum()
)

print(
    "Remaining duplicate user-week records:",
    remaining_duplicates
)

if remaining_duplicates != 0:

    raise ValueError(
        "Duplicate resolution failed"
    )

if df.empty:

    raise ValueError(
        "No valid weekly records available"
    )

# =====================================================
# 11. SAVE RESOLVED WEEKLY DATASET
# =====================================================

df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

resolved_file = (
    FEATURE_DIR /
    "weekly_nutrition_resolved.csv"
)

df.to_csv(
    resolved_file,
    index=False
)

resolved_rows = len(df)

# =====================================================
# 12. SORT CHRONOLOGICALLY
# =====================================================

df = df.sort_values(
    ["user_id", "week_timestamp"]
).reset_index(drop=True)

grouped = df.groupby(
    "user_id",
    sort=False
)

# =====================================================
# 13. CREATE NEXT-WEEK PREDICTION TARGET
# =====================================================

df["next_week_compliance"] = (
    grouped[TARGET].shift(-1)
)

df["target_week_timestamp"] = (
    grouped["week_timestamp"].shift(-1)
)

df["target_gap_days"] = (
    df["target_week_timestamp"]
    - df["week_timestamp"]
).dt.days

# =====================================================
# 14. CREATE PREVIOUS-WEEK FEATURES
# =====================================================

df["previous_week_compliance"] = (
    grouped[TARGET].shift(1)
)

previous_date = (
    grouped["week_timestamp"].shift(1)
)

previous_gap = (
    df["week_timestamp"] - previous_date
).dt.days

# Remove previous-week values when weeks
# are not consecutive.

df.loc[
    previous_gap.ne(7),
    "previous_week_compliance"
] = np.nan

df["weekly_compliance_change"] = (
    df[TARGET]
    - df["previous_week_compliance"]
)

# =====================================================
# 15. IDENTIFY CONTINUOUS HISTORY SEGMENTS
# =====================================================

new_segment = previous_gap.ne(7)

df["history_segment"] = (
    new_segment.groupby(df["user_id"])
    .cumsum()
)

history_groups = df.groupby(
    ["user_id", "history_segment"]
)[TARGET]

# =====================================================
# 16. CREATE ROLLING FEATURES
# =====================================================

df["compliance_rolling_3weeks"] = (
    history_groups.transform(
        lambda values: values.rolling(
            window=3,
            min_periods=3
        ).mean()
    )
)

df["compliance_rolling_4weeks"] = (
    history_groups.transform(
        lambda values: values.rolling(
            window=4,
            min_periods=4
        ).mean()
    )
)

df["compliance_std_4weeks"] = (
    history_groups.transform(
        lambda values: values.rolling(
            window=4,
            min_periods=4
        ).std()
    )
)

# =====================================================
# 17. CREATE CALENDAR FEATURES
# =====================================================

df["month"] = (
    df["week_timestamp"].dt.month
)

df["week_of_year"] = (
    df["week_timestamp"]
    .dt.isocalendar()
    .week
    .astype(int)
)

# =====================================================
# 18. KEEP ONLY CONSECUTIVE FUTURE TARGETS
# =====================================================

before_target_filter = len(df)

df = df[
    df["target_gap_days"].eq(7)
].copy()

df = df.dropna(
    subset=["next_week_compliance"]
)

df = df[
    df["next_week_compliance"].between(0, 1)
].copy()

unavailable_future_targets = (
    before_target_filter - len(df)
)

if df.empty:

    raise ValueError(
        "No consecutive weekly targets found"
    )

# =====================================================
# 19. SELECT BASELINE MODEL INPUT FEATURES
# =====================================================

model_features = [
    TARGET,
    "previous_week_compliance",
    "weekly_compliance_change",
    "compliance_rolling_3weeks",
    "compliance_rolling_4weeks",
    "compliance_std_4weeks",
    "month",
    "week_of_year"
]

metadata_columns = [
    "user_id",
    "week_timestamp",
    "target_week_timestamp"
]

final_columns = (
    metadata_columns
    + model_features
    + ["next_week_compliance"]
)

df = df[final_columns].copy()

# =====================================================
# 20. ADD DATA PROVENANCE
# =====================================================

df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

# =====================================================
# 21. FINAL DATA VALIDATION
# =====================================================

final_duplicates = int(
    df.duplicated(
        subset=key_columns
    ).sum()
)

if final_duplicates != 0:

    raise ValueError(
        "Final dataset contains duplicate weeks"
    )

target_gap = (
    df["target_week_timestamp"]
    - df["week_timestamp"]
).dt.days

if not target_gap.eq(7).all():

    raise ValueError(
        "Invalid future target alignment"
    )

print("\nFINAL VALIDATION")
print("Duplicate user-week records:", final_duplicates)
print("Target alignment: SUCCESS")
print("Target range validation: SUCCESS")

# =====================================================
# 22. SAVE MODEL 2 FEATURE DATASET
# =====================================================

output_file = (
    FEATURE_DIR /
    "model2_compliance_features.csv"
)

df.to_csv(
    output_file,
    index=False
)

# =====================================================
# 23. GENERATE FEATURE SUMMARY
# =====================================================

feature_summary = pd.DataFrame({
    "column": df.columns,
    "data_type": df.dtypes.astype(str).values,
    "missing_values": df.isna().sum().values,
    "missing_percentage": (
        df.isna().mean().values * 100
    ).round(2)
})

feature_summary.to_csv(
    REPORT_DIR /
    "model2_feature_summary.csv",
    index=False
)

# =====================================================
# 24. SAVE NUTRITION FEATURE CANDIDATES
# =====================================================

pd.DataFrame({
    "candidate_nutrition_feature": numeric_columns
}).to_csv(
    REPORT_DIR /
    "model2_nutrition_candidates.csv",
    index=False
)

# =====================================================
# 25. GENERATE FINAL PREPARATION REPORT
# =====================================================

summary = pd.DataFrame([{

    "original_rows": original_rows,

    "invalid_rows": invalid_rows,

    "exact_duplicates_removed":
        exact_duplicates_removed,

    "records_in_duplicate_groups":
        duplicate_record_count,

    "duplicate_user_week_groups":
        duplicate_group_count,

    "extra_rows_consolidated":
        aggregation_rows_removed,

    "resolved_weekly_rows":
        resolved_rows,

    "remaining_duplicate_weeks":
        remaining_duplicates,

    "unavailable_future_targets":
        unavailable_future_targets,

    "final_feature_rows":
        len(df),

    "unique_users":
        df["user_id"].nunique(),

    "total_columns":
        len(df.columns),

    "baseline_predictors":
        len(model_features),

    "mean_target_compliance":
        df["next_week_compliance"].mean()

}])

summary.to_csv(
    REPORT_DIR /
    "model2_preparation_summary.csv",
    index=False
)

# =====================================================
# 26. DISPLAY FINAL RESULTS
# =====================================================

print("\n" + "=" * 65)
print("FINAL MODEL 2 FEATURE SUMMARY")
print("=" * 65)

for column in summary.columns:

    print(
        f"{column}: "
        f"{summary.iloc[0][column]}"
    )

print("\nMODEL INPUT FEATURES")

for index, col in enumerate(
    model_features,
    start=1
):

    print(f"{index}. {col}")

print("\nTARGET STATISTICS")

print(
    df["next_week_compliance"]
    .describe()
    .to_string()
)

print("\nSAMPLE FEATURE DATA")

print(
    df[
        [
            "user_id",
            "week_timestamp",
            TARGET,
            "next_week_compliance"
        ]
    ]
    .head(10)
    .to_string(index=False)
)

print("\nResolved weekly dataset:", resolved_file)

print("Saved model dataset:", output_file)

print("Reports saved in:", REPORT_DIR)

print("\n" + "=" * 65)
print("COMPLIANCE FEATURE ENGINEERING COMPLETED")
print("=" * 65)
