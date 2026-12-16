
from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE_DIR / "data" / "cleaned" /
    "user_weekly_context_cleaned.csv"
)

OUTPUT_DIR = BASE_DIR / "data" / "ml_ready"
REPORT_DIR = BASE_DIR / "reports" / "preprocessing"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 65)
print("NUTRICARE AI - WEEKLY NUTRITION PREPARATION")
print("=" * 65)

# 1. Load weekly nutrition dataset

df = pd.read_csv(
    INPUT_FILE,
    dtype={"user_id": "string"},
    low_memory=False
)

original_rows = len(df)

print("\nOriginal dataset shape:", df.shape)

print("\nAVAILABLE COLUMNS")

for index, column in enumerate(df.columns, 1):
    print(f"{index}. {column}")

# 2. Load valid patient IDs

patients = pd.read_csv(
    OUTPUT_DIR / "patient_features.csv",
    dtype={"user_id": "string"}
)

valid_users = set(
    patients["user_id"].dropna()
)

# 3. Validate user IDs

if "user_id" not in df.columns:
    raise ValueError("user_id column not found")

df["user_id"] = df["user_id"].str.strip()

invalid_users = (
    df["user_id"].isna() |
    ~df["user_id"].isin(valid_users)
)

invalid_user_count = int(invalid_users.sum())

df = df.loc[~invalid_users].copy()

# 4. Remove exact duplicate rows

before = len(df)

df = df.drop_duplicates().copy()

duplicates_removed = before - len(df)

# 5. Identify numeric nutrition features

nutrition_keywords = [
    "calorie",
    "protein",
    "carb",
    "fat",
    "fiber",
    "fibre",
    "nutrient",
    "compliance",
    "rda"
]

numeric_candidates = [
    col for col in df.columns
    if any(
        keyword in col.lower()
        for keyword in nutrition_keywords
    )
]

numeric_columns = []

conversion_report = []

for col in numeric_candidates:

    converted = pd.to_numeric(
        df[col],
        errors="coerce"
    )

    original_non_null = df[col].notna().sum()

    converted_non_null = converted.notna().sum()

    if original_non_null == 0:
        continue

    conversion_rate = (
        converted_non_null / original_non_null
    )

    # Avoid converting categorical columns

    if conversion_rate >= 0.95:

        df[col] = converted.replace(
            [np.inf, -np.inf],
            np.nan
        )

        numeric_columns.append(col)

        conversion_report.append({
            "column": col,
            "conversion_rate": conversion_rate,
            "missing_values": int(
                df[col].isna().sum()
            )
        })

# 6. Identify possible time columns

time_columns = [
    col for col in df.columns
    if any(
        keyword in col.lower()
        for keyword in ["week", "date", "year"]
    )
]

# 7. Identify possible compliance targets

target_candidates = [
    col for col in numeric_columns
    if "compliance" in col.lower()
]

# 8. Generate numeric statistics

if numeric_columns:

    numeric_summary = (
        df[numeric_columns]
        .describe()
        .transpose()
    )

    numeric_summary.to_csv(
        REPORT_DIR /
        "weekly_numeric_statistics.csv"
    )

# 9. Missing value analysis

missing_report = pd.DataFrame({
    "column": df.columns,
    "missing_values": df.isna().sum().values,
    "missing_percentage": (
        df.isna().mean().values * 100
    ).round(2)
})

missing_report.to_csv(
    REPORT_DIR /
    "weekly_missing_values.csv",
    index=False
)

# 10. Add data provenance

df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

# 11. Save prepared weekly dataset

output_file = (
    OUTPUT_DIR / "weekly_nutrition.csv"
)

df.to_csv(
    output_file,
    index=False
)

# 12. Save feature conversion report

pd.DataFrame(conversion_report).to_csv(
    REPORT_DIR /
    "weekly_numeric_features.csv",
    index=False
)

# 13. Final preparation summary

summary = pd.DataFrame([{
    "original_rows": original_rows,
    "prepared_rows": len(df),
    "invalid_user_records": invalid_user_count,
    "duplicates_removed": duplicates_removed,
    "unique_users": df["user_id"].nunique(),
    "numeric_features": len(numeric_columns),
    "remaining_missing_values": int(
        df.isna().sum().sum()
    )
}])

summary.to_csv(
    REPORT_DIR /
    "weekly_preparation_summary.csv",
    index=False
)

print("\n" + "=" * 65)
print("FINAL WEEKLY NUTRITION SUMMARY")
print("=" * 65)

print(summary.to_string(index=False))

print("\nNUMERIC NUTRITION FEATURES")

for col in numeric_columns:
    print(col)

print("\nPOSSIBLE TIME COLUMNS")

for col in time_columns:
    print(col)

print("\nPOSSIBLE COMPLIANCE TARGETS")

for col in target_candidates:

    print("\nColumn:", col)

    print(df[col].describe().to_string())

print("\nSaved dataset:", output_file)

print("Reports saved in:", REPORT_DIR)

print("\nWEEKLY NUTRITION PREPARATION COMPLETED")
