
from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE_DIR / "data" / "cleaned" /
    "health_outcomes_cleaned.csv"
)

OUTPUT_DIR = BASE_DIR / "data" / "ml_ready"
REPORT_DIR = BASE_DIR / "reports" / "preprocessing"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 65)
print("NUTRICARE AI - HEALTH OUTCOME PREPARATION")
print("=" * 65)

# 1. Load health outcome dataset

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

# 5. Identify numeric health features

health_keywords = [
    "bmi",
    "weight",
    "compliance",
    "severity",
    "score",
    "change",
    "improvement"
]

numeric_columns = []
conversion_report = []

for col in df.columns:

    if not any(
        keyword in col.lower()
        for keyword in health_keywords
    ):
        continue

    converted = pd.to_numeric(
        df[col],
        errors="coerce"
    ).replace(
        [np.inf, -np.inf],
        np.nan
    )

    original_non_null = df[col].notna().sum()

    if original_non_null == 0:
        continue

    conversion_rate = (
        converted.notna().sum() /
        original_non_null
    )

    if conversion_rate >= 0.95:

        df[col] = converted

        numeric_columns.append(col)

        conversion_report.append({
            "column": col,
            "conversion_rate": conversion_rate,
            "missing_values": int(
                df[col].isna().sum()
            )
        })

# 6. Identify time-related columns

time_columns = [
    col for col in df.columns
    if any(
        keyword in col.lower()
        for keyword in [
            "date",
            "quarter",
            "period",
            "year",
            "month"
        ]
    )
]

# 7. Identify possible prediction targets

target_candidates = [
    col for col in df.columns
    if any(
        keyword in col.lower()
        for keyword in [
            "trend",
            "outcome",
            "improvement",
            "severity_change"
        ]
    )
    and not col.lower().endswith("_id")
]

# 8. Analyze categorical health targets

target_reports = []

print("\nPOSSIBLE HEALTH PREDICTION TARGETS")

for col in target_candidates:

    print("\nColumn:", col)

    if df[col].nunique() <= 30:

        distribution = (
            df[col]
            .value_counts(dropna=False)
        )

        print(distribution.to_string())

        for value, count in distribution.items():

            target_reports.append({
                "target_column": col,
                "value": str(value),
                "count": int(count)
            })

    elif pd.api.types.is_numeric_dtype(df[col]):

        print(df[col].describe().to_string())

    else:

        print("Unique values:", df[col].nunique())

# 9. Numeric health statistics

if numeric_columns:

    df[numeric_columns].describe().transpose().to_csv(
        REPORT_DIR / "health_numeric_statistics.csv"
    )

# 10. Missing value analysis

missing_report = pd.DataFrame({
    "column": df.columns,
    "missing_values": df.isna().sum().values,
    "missing_percentage": (
        df.isna().mean().values * 100
    ).round(2)
})

missing_report.to_csv(
    REPORT_DIR / "health_missing_values.csv",
    index=False
)

# 11. Add data provenance

df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

# 12. Save prepared health dataset

output_file = (
    OUTPUT_DIR / "health_outcomes_prepared.csv"
)

df.to_csv(output_file, index=False)

# 13. Save reports

pd.DataFrame(
    conversion_report,
    columns=[
        "column",
        "conversion_rate",
        "missing_values"
    ]
).to_csv(
    REPORT_DIR / "health_numeric_features.csv",
    index=False
)

pd.DataFrame(
    target_reports,
    columns=[
        "target_column",
        "value",
        "count"
    ]
).to_csv(
    REPORT_DIR / "health_target_distribution.csv",
    index=False
)

# 14. Final summary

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
    REPORT_DIR / "health_preparation_summary.csv",
    index=False
)

print("\n" + "=" * 65)
print("FINAL HEALTH OUTCOME SUMMARY")
print("=" * 65)

print(summary.to_string(index=False))

print("\nNUMERIC HEALTH FEATURES")

for col in numeric_columns:
    print(col)

print("\nPOSSIBLE TIME COLUMNS")

for col in time_columns:
    print(col)

print("\nPOSSIBLE TARGET COLUMNS")

for col in target_candidates:
    print(col)

print("\nSaved dataset:", output_file)
print("Reports saved in:", REPORT_DIR)

print("\nHEALTH OUTCOME PREPARATION COMPLETED")
