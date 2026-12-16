
from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "data" / "ml_ready"
OUTPUT_DIR = BASE_DIR / "data" / "features"
REPORT_DIR = BASE_DIR / "reports" / "features"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 65)
print("NUTRICARE AI - PATIENT FEATURE ENGINEERING")
print("=" * 65)

# 1. Load prepared patient profiles

df = pd.read_csv(
    INPUT_DIR / "patient_features.csv",
    dtype={"user_id": "string"},
    low_memory=False
)

print("Original shape:", df.shape)

# 2. Validate required columns

required_columns = [
    "user_id",
    "age",
    "gender",
    "height_cm",
    "weight_kg",
    "bmi",
    "conditions",
    "allergies",
    "dietary_restrictions"
]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )

if df["user_id"].isna().any():
    raise ValueError("Missing user IDs")

if df["user_id"].duplicated().any():
    raise ValueError("Duplicate user IDs")

# 3. Convert numeric features

numeric_columns = [
    "age",
    "height_cm",
    "weight_kg",
    "bmi",
    "sleep_hours"
]

for col in numeric_columns:

    if col in df.columns:

        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        ).replace(
            [np.inf, -np.inf],
            np.nan
        )

# 4. Calculate BMI

valid_measurements = (
    df["height_cm"].gt(0) &
    df["weight_kg"].gt(0)
)

df["calculated_bmi"] = np.nan

df.loc[
    valid_measurements,
    "calculated_bmi"
] = (
    df.loc[valid_measurements, "weight_kg"] /
    (
        df.loc[valid_measurements, "height_cm"]
        / 100
    ) ** 2
).round(2)

# 5. Create age groups

df["age_group"] = pd.cut(
    df["age"],
    bins=[17, 25, 35, 45, 55, 65, np.inf],
    labels=[
        "18-25",
        "26-35",
        "36-45",
        "46-55",
        "56-65",
        "above_65"
    ]
)

# 6. Standardize health conditions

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
    "gluten_intolerance"
]

condition_text = (
    df["conditions"]
    .astype("string")
    .str.strip()
    .str.lower()
    .fillna("unknown")
)

condition_sets = condition_text.apply(
    lambda value: {
        item.strip()
        for item in value.split("|")
        if item.strip()
    }
)

unknown_mask = condition_text.isin(
    ["unknown", "", "nan", "null"]
)

df["condition_status_unknown"] = (
    unknown_mask.astype(int)
)

# 7. Multi-label condition encoding

for condition in conditions:

    column = f"has_{condition}"

    df[column] = condition_sets.apply(
        lambda values: int(condition in values)
    ).astype("Int8")

    # Unknown condition history is not
    # equivalent to absence of disease

    df.loc[unknown_mask, column] = pd.NA

# 8. Count recorded conditions

condition_columns = [
    f"has_{condition}"
    for condition in conditions
]

df["recorded_condition_count"] = (
    df[condition_columns]
    .sum(axis=1, min_count=1)
)

# 9. Standardize categorical features

categorical_columns = [
    "gender",
    "activity_level",
    "fitness_goal",
    "cuisine_preferences",
    "dietary_restrictions",
    "allergies",
    "region"
]

for col in categorical_columns:

    if col in df.columns:

        df[col] = (
            df[col]
            .astype("string")
            .str.strip()
            .str.lower()
            .replace("", pd.NA)
            .fillna("unknown")
        )

# 10. Verify condition encoding

condition_summary = pd.DataFrame({
    "condition": conditions,
    "positive_count": [
        int(df[col].sum())
        for col in condition_columns
    ],
    "unknown_count": [
        int(df[col].isna().sum())
        for col in condition_columns
    ]
})

condition_summary.to_csv(
    REPORT_DIR / "condition_encoding_summary.csv",
    index=False
)

# 11. Preserve synthetic data provenance

df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

# 12. Save engineered features

output_file = (
    OUTPUT_DIR / "patient_engineered.csv"
)

df.to_csv(output_file, index=False)

# 13. Save feature summary

feature_summary = pd.DataFrame({
    "column": df.columns,
    "data_type": [
        str(dtype) for dtype in df.dtypes
    ],
    "missing_values": df.isna().sum().values
})

feature_summary.to_csv(
    REPORT_DIR / "patient_engineered_summary.csv",
    index=False
)

# 14. Final output

print("\nFINAL PATIENT FEATURE SUMMARY")

print("Total profiles:", len(df))
print("Total columns:", len(df.columns))
print("Unique users:", df["user_id"].nunique())
print("Duplicate IDs:", df["user_id"].duplicated().sum())

print(
    "Unknown condition profiles:",
    int(unknown_mask.sum())
)

print("\nENCODED HEALTH CONDITIONS")
print(condition_summary.to_string(index=False))

print("\nAGE GROUP DISTRIBUTION")
print(
    df["age_group"]
    .value_counts(dropna=False)
    .to_string()
)

print("\nSaved dataset:", output_file)
print("Reports saved in:", REPORT_DIR)

print("\nPATIENT FEATURE ENGINEERING COMPLETED")
