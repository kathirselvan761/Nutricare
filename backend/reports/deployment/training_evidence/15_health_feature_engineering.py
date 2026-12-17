
from pathlib import Path
import pandas as pd
import numpy as np

# =====================================================
# NUTRICARE AI
# STEP 7.4 - HEALTH TREND FEATURE ENGINEERING
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "data" / "ml_ready"
FEATURE_DIR = BASE_DIR / "data" / "features"
REPORT_DIR = BASE_DIR / "reports" / "features"

FEATURE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILE = (
    INPUT_DIR / "health_outcomes_prepared.csv"
)

TARGET = "health_trend"

print("=" * 65)
print("NUTRICARE AI - HEALTH FEATURE ENGINEERING")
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

print("\nAVAILABLE COLUMNS")
print(df.columns.tolist())

# =====================================================
# 2. VERIFY REQUIRED COLUMNS
# =====================================================

numeric_columns = [
    "bmi_change",
    "current_bmi",
    "condition_severity_change",
    "nutritional_gap_score",
    "compliance_rate",
    "compliance_improvement"
]

required_columns = [
    "user_id",
    "year",
    "quarter",
    TARGET
] + numeric_columns

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )

print("\nColumn verification: SUCCESS")

# =====================================================
# 3. STANDARDIZE USER IDS
# =====================================================

df["user_id"] = (
    df["user_id"]
    .str.strip()
    .replace("", pd.NA)
)

# =====================================================
# 4. STANDARDIZE HEALTH TREND
# =====================================================

df[TARGET] = (
    df[TARGET]
    .astype("string")
    .str.strip()
    .str.lower()
    .replace("", pd.NA)
)

print("\nORIGINAL HEALTH TREND DISTRIBUTION")

print(
    df[TARGET]
    .value_counts(dropna=False)
    .to_string()
)

valid_trends = [
    "improving",
    "stable",
    "declining"
]

unexpected_trends = sorted(
    set(df[TARGET].dropna())
    - set(valid_trends)
)

if unexpected_trends:
    raise ValueError(
        f"Unexpected health trend labels: "
        f"{unexpected_trends}"
    )

# =====================================================
# 5. CONVERT NUMERIC FEATURES
# =====================================================

for col in numeric_columns:

    df[col] = pd.to_numeric(
        df[col],
        errors="coerce"
    ).replace(
        [np.inf, -np.inf],
        np.nan
    )

# Invalid BMI values become missing

df.loc[
    df["current_bmi"].le(0),
    "current_bmi"
] = np.nan

# Compliance rate is expected between 0 and 1

df.loc[
    ~df["compliance_rate"].between(0, 1),
    "compliance_rate"
] = np.nan

# =====================================================
# 6. STANDARDIZE YEAR AND QUARTER
# =====================================================

df["year"] = pd.to_numeric(
    df["year"],
    errors="coerce"
)

# Supports 1, 2, 3, 4 and Q1, Q2, Q3, Q4

df["quarter"] = pd.to_numeric(
    df["quarter"]
    .astype("string")
    .str.strip()
    .str.upper()
    .str.replace(r"^Q", "", regex=True),
    errors="coerce"
)

valid_period = (
    df["year"].between(1900, 2100) &
    df["year"].mod(1).eq(0) &
    df["quarter"].isin([1, 2, 3, 4])
)

before_validation = len(df)

df = df.loc[valid_period].copy()

df = df.dropna(
    subset=["user_id", TARGET]
)

invalid_rows = (
    before_validation - len(df)
)

df["year"] = df["year"].astype(int)
df["quarter"] = df["quarter"].astype(int)

# Continuous quarter index

df["quarter_index"] = (
    df["year"] * 4
    + df["quarter"] - 1
)

df["quarter_start"] = pd.to_datetime({
    "year": df["year"],
    "month": (df["quarter"] - 1) * 3 + 1,
    "day": 1
})

print("\nInvalid records excluded:", invalid_rows)

# =====================================================
# 7. REMOVE EXACT DUPLICATE ROWS
# =====================================================

before_exact = len(df)

df = df.drop_duplicates().copy()

exact_duplicates_removed = (
    before_exact - len(df)
)

# =====================================================
# 8. IDENTIFY DUPLICATE USER-QUARTER RECORDS
# =====================================================

key_columns = [
    "user_id",
    "quarter_index"
]

duplicate_mask = df.duplicated(
    subset=key_columns,
    keep=False
)

duplicate_records = df.loc[
    duplicate_mask
].copy()

duplicate_records.to_csv(
    REPORT_DIR / "duplicate_user_quarters.csv",
    index=False
)

duplicate_record_count = len(
    duplicate_records
)

print("\nDUPLICATE QUARTER CHECK")

print(
    "Records in duplicate groups:",
    duplicate_record_count
)

# =====================================================
# 9. CHECK CONFLICTING QUARTER RECORDS
# =====================================================

# Do not average conflicting health outcomes.
# Exclude ambiguous user-quarter groups.

comparison_columns = (
    numeric_columns + [TARGET]
)

variation = (
    df.groupby(key_columns)[comparison_columns]
    .nunique(dropna=False)
)

conflicting_keys = (
    variation.gt(1)
    .any(axis=1)
)

conflicting_keys = (
    conflicting_keys[conflicting_keys]
    .reset_index()[key_columns]
)

conflicting_group_count = len(
    conflicting_keys
)

df = df.merge(
    conflicting_keys.assign(
        conflicting_quarter=True
    ),
    on=key_columns,
    how="left",
    validate="many_to_one"
)

conflict_mask = df[
    "conflicting_quarter"
].eq(True)

conflicting_rows_removed = int(
    conflict_mask.sum()
)

df.loc[conflict_mask].to_csv(
    REPORT_DIR /
    "conflicting_health_quarters.csv",
    index=False
)

df = df.loc[~conflict_mask].copy()

df = df.drop(
    columns=["conflicting_quarter"]
)

# =====================================================
# 10. CONSOLIDATE EQUIVALENT QUARTER RECORDS
# =====================================================

before_consolidation = len(df)

df = df.drop_duplicates(
    subset=key_columns
).copy()

equivalent_rows_removed = (
    before_consolidation - len(df)
)

remaining_duplicates = int(
    df.duplicated(
        subset=key_columns
    ).sum()
)

if remaining_duplicates != 0:
    raise ValueError(
        "Duplicate quarter resolution failed"
    )

if df.empty:
    raise ValueError(
        "No valid health records remain"
    )

print(
    "Conflicting quarter groups:",
    conflicting_group_count
)

print(
    "Conflicting rows excluded:",
    conflicting_rows_removed
)

print(
    "Equivalent rows consolidated:",
    equivalent_rows_removed
)

print(
    "Remaining duplicate quarters:",
    remaining_duplicates
)

# =====================================================
# 11. SAVE RESOLVED HEALTH DATASET
# =====================================================

df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

resolved_file = (
    FEATURE_DIR /
    "health_outcomes_resolved.csv"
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
    ["user_id", "quarter_index"]
).reset_index(drop=True)

grouped = df.groupby(
    "user_id",
    sort=False
)

# =====================================================
# 13. CREATE NEXT-QUARTER TARGET
# =====================================================

df["next_quarter_health_trend"] = (
    grouped[TARGET].shift(-1)
)

df["target_quarter_index"] = (
    grouped["quarter_index"].shift(-1)
)

df["target_quarter_start"] = (
    grouped["quarter_start"].shift(-1)
)

df["target_quarter_gap"] = (
    df["target_quarter_index"]
    - df["quarter_index"]
)

# =====================================================
# 14. CREATE PREVIOUS-QUARTER FEATURES
# =====================================================

df["previous_quarter_bmi"] = (
    grouped["current_bmi"].shift(1)
)

df["previous_quarter_compliance"] = (
    grouped["compliance_rate"].shift(1)
)

previous_index = (
    grouped["quarter_index"].shift(1)
)

previous_gap = (
    df["quarter_index"] - previous_index
)

# Prevent connecting non-consecutive quarters

historical_columns = [
    "previous_quarter_bmi",
    "previous_quarter_compliance"
]

df.loc[
    previous_gap.ne(1),
    historical_columns
] = np.nan

# =====================================================
# 15. CREATE HISTORICAL CHANGE FEATURES
# =====================================================

df["quarterly_bmi_difference"] = (
    df["current_bmi"]
    - df["previous_quarter_bmi"]
)

df["quarterly_compliance_difference"] = (
    df["compliance_rate"]
    - df["previous_quarter_compliance"]
)

# =====================================================
# 16. CREATE CONTINUOUS HISTORY SEGMENTS
# =====================================================

new_segment = previous_gap.ne(1)

df["history_segment"] = (
    new_segment.groupby(df["user_id"])
    .cumsum()
)

history_groups = df.groupby(
    ["user_id", "history_segment"]
)

# =====================================================
# 17. CREATE ROLLING FEATURES
# =====================================================

df["bmi_rolling_2quarters"] = (
    history_groups["current_bmi"]
    .transform(
        lambda values: values.rolling(
            window=2,
            min_periods=2
        ).mean()
    )
)

df["compliance_rolling_2quarters"] = (
    history_groups["compliance_rate"]
    .transform(
        lambda values: values.rolling(
            window=2,
            min_periods=2
        ).mean()
    )
)

# =====================================================
# 18. KEEP CONSECUTIVE FUTURE TARGETS
# =====================================================

before_target_filter = len(df)

df = df.loc[
    df["target_quarter_gap"].eq(1)
].copy()

df = df.dropna(
    subset=["next_quarter_health_trend"]
)

unavailable_future_targets = (
    before_target_filter - len(df)
)

if df.empty:
    raise ValueError(
        "No consecutive quarterly targets found"
    )

# =====================================================
# 19. SELECT MODEL INPUT FEATURES
# =====================================================

model_features = [
    "current_bmi",
    "bmi_change",
    "condition_severity_change",
    "nutritional_gap_score",
    "compliance_rate",
    "compliance_improvement",
    "health_trend",
    "previous_quarter_bmi",
    "previous_quarter_compliance",
    "quarterly_bmi_difference",
    "quarterly_compliance_difference",
    "bmi_rolling_2quarters",
    "compliance_rolling_2quarters",
    "quarter"
]

metadata_columns = [
    "user_id",
    "year",
    "quarter_index",
    "quarter_start",
    "target_quarter_index",
    "target_quarter_start"
]

final_columns = (
    metadata_columns
    + model_features
    + ["next_quarter_health_trend"]
)

df = df[final_columns].copy()

# =====================================================
# 20. PRESERVE DATA PROVENANCE
# =====================================================

df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

# =====================================================
# 21. FINAL VALIDATION
# =====================================================

if df.duplicated(
    subset=key_columns
).any():
    raise ValueError(
        "Duplicate user-quarter records found"
    )

target_gap = (
    df["target_quarter_index"]
    - df["quarter_index"]
)

if not target_gap.eq(1).all():
    raise ValueError(
        "Invalid future target alignment"
    )

if not df[
    "next_quarter_health_trend"
].isin(valid_trends).all():

    raise ValueError(
        "Invalid target categories"
    )

print("\nFINAL VALIDATION")
print("Duplicate quarter validation: SUCCESS")
print("Future target alignment: SUCCESS")
print("Target category validation: SUCCESS")

# =====================================================
# 22. SAVE MODEL 3 FEATURE DATASET
# =====================================================

output_file = (
    FEATURE_DIR /
    "model3_health_features.csv"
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
    "model3_feature_summary.csv",
    index=False
)

# =====================================================
# 24. TARGET DISTRIBUTION
# =====================================================

target_distribution = (
    df["next_quarter_health_trend"]
    .value_counts()
    .rename_axis("health_trend")
    .reset_index(name="count")
)

target_distribution["percentage"] = (
    target_distribution["count"]
    / len(df) * 100
).round(2)

target_distribution.to_csv(
    REPORT_DIR /
    "model3_target_distribution.csv",
    index=False
)

# =====================================================
# 25. PREPARATION SUMMARY
# =====================================================

summary = pd.DataFrame([{

    "original_rows": original_rows,

    "invalid_rows": invalid_rows,

    "exact_duplicates_removed":
        exact_duplicates_removed,

    "records_in_duplicate_groups":
        duplicate_record_count,

    "conflicting_quarter_groups":
        conflicting_group_count,

    "conflicting_rows_removed":
        conflicting_rows_removed,

    "equivalent_rows_removed":
        equivalent_rows_removed,

    "resolved_health_rows":
        resolved_rows,

    "remaining_duplicate_quarters":
        remaining_duplicates,

    "unavailable_future_targets":
        unavailable_future_targets,

    "final_feature_rows":
        len(df),

    "unique_users":
        df["user_id"].nunique(),

    "total_columns":
        len(df.columns),

    "model_input_features":
        len(model_features),

    "target_classes":
        df["next_quarter_health_trend"].nunique()

}])

summary.to_csv(
    REPORT_DIR /
    "model3_preparation_summary.csv",
    index=False
)

# =====================================================
# 26. DISPLAY FINAL RESULTS
# =====================================================

print("\n" + "=" * 65)
print("FINAL MODEL 3 FEATURE SUMMARY")
print("=" * 65)

for col in summary.columns:

    print(
        f"{col}: "
        f"{summary.iloc[0][col]}"
    )

print("\nMODEL INPUT FEATURES")

for index, col in enumerate(
    model_features,
    start=1
):

    print(f"{index}. {col}")

print("\nTARGET DISTRIBUTION")

print(
    target_distribution.to_string(
        index=False
    )
)

print("\nSAMPLE FEATURE DATA")

print(
    df[[
        "user_id",
        "quarter_start",
        "current_bmi",
        "health_trend",
        "next_quarter_health_trend"
    ]]
    .head(10)
    .to_string(index=False)
)

print("\nResolved health dataset:", resolved_file)

print("Saved model dataset:", output_file)

print("Reports saved in:", REPORT_DIR)

print("\n" + "=" * 65)
print("HEALTH FEATURE ENGINEERING COMPLETED")
print("=" * 65)
