
from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent

CLEAN_DIR = BASE_DIR / "data" / "cleaned"
OUTPUT_DIR = BASE_DIR / "data" / "ml_ready"
REPORT_DIR = BASE_DIR / "reports" / "preprocessing"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 60)
print("NUTRICARE AI - PATIENT FEATURE PREPARATION")
print("=" * 60)

# 1. Load cleaned user profiles

users = pd.read_csv(
    CLEAN_DIR / "users_cleaned.csv",
    dtype={"user_id": "string"}
)

print("Original shape:", users.shape)

# 2. Select required features

selected_columns = [
    "user_id",
    "age",
    "gender",
    "height_cm",
    "weight_kg",
    "bmi",
    "conditions",
    "allergies",
    "dietary_restrictions",
    "activity_level",
    "is_vegetarian",
    "is_vegan",
    "is_jain",
    "is_halal",
    "fitness_goal",
    "sleep_hours",
    "family_history",
    "cuisine_preferences",
    "region",
    "is_synthetic",
    "data_source"
]

missing_columns = [
    col for col in selected_columns
    if col not in users.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )

df = users[selected_columns].copy()

# 3. Verify user IDs

if df["user_id"].isna().any():
    raise ValueError("Missing user IDs")

if df["user_id"].duplicated().any():
    raise ValueError("Duplicate user IDs")

# 4. Convert numeric features

numeric_columns = [
    "age",
    "height_cm",
    "weight_kg",
    "bmi",
    "sleep_hours"
]

for col in numeric_columns:
    df[col] = pd.to_numeric(
        df[col],
        errors="coerce"
    )

    df[col] = df[col].replace(
        [np.inf, -np.inf],
        np.nan
    )

# 5. Identify invalid measurements

df.loc[df["age"] <= 0, "age"] = np.nan

df.loc[
    df["height_cm"] <= 0,
    "height_cm"
] = np.nan

df.loc[
    df["weight_kg"] <= 0,
    "weight_kg"
] = np.nan

df.loc[df["bmi"] <= 0, "bmi"] = np.nan

df.loc[
    ~df["sleep_hours"].between(0, 24),
    "sleep_hours"
] = np.nan

# 6. Recalculate BMI for verification

df["bmi_calculated"] = (
    df["weight_kg"] /
    (df["height_cm"] / 100) ** 2
).round(2)

df["bmi_difference"] = (
    df["bmi"] - df["bmi_calculated"]
).abs().round(2)

# 7. Preserve missing health information

health_columns = [
    "conditions",
    "allergies",
    "dietary_restrictions"
]

for col in health_columns:

    df[f"{col}_unknown"] = df[col].isna()

    df[col] = (
        df[col]
        .astype("string")
        .str.strip()
        .str.lower()
        .fillna("unknown")
    )

# 8. Extract individual health conditions

condition_series = (
    df["conditions"]
    .str.split("|", regex=False)
    .explode()
    .str.strip()
)

condition_summary = (
    condition_series[
        ~condition_series.isin(
            ["unknown", "none", ""]
        )
    ]
    .value_counts()
    .rename_axis("condition")
    .reset_index(name="user_count")
)

condition_summary.to_csv(
    REPORT_DIR / "available_conditions.csv",
    index=False
)

# 9. Save missing value report

missing_report = pd.DataFrame({
    "column": df.columns,
    "missing_values": df.isna().sum().values
})

missing_report.to_csv(
    REPORT_DIR / "patient_missing_values.csv",
    index=False
)

# 10. Save prepared patient profiles

output_file = (
    OUTPUT_DIR / "patient_features.csv"
)

df.to_csv(output_file, index=False)

# 11. Final summary

print("\nSelected patient columns:",
      len(selected_columns))

print("Final dataset shape:", df.shape)

print("Total patients:", len(df))

print("Unique user IDs:",
      df["user_id"].nunique())

print("Duplicate user IDs:",
      df["user_id"].duplicated().sum())

print("Unknown conditions:",
      df["conditions_unknown"].sum())

print("Unknown allergies:",
      df["allergies_unknown"].sum())

print("Unknown dietary restrictions:",
      df["dietary_restrictions_unknown"].sum())

print("\nBMI difference above 0.5:",
      (df["bmi_difference"] > 0.5).sum())

print("\nAVAILABLE HEALTH CONDITIONS")
print(condition_summary.to_string(index=False))

print("\nSaved dataset:", output_file)
print("Reports saved in:", REPORT_DIR)

print("\nPATIENT FEATURE PREPARATION COMPLETED")
