
from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "data" / "ml_ready"
FEATURE_DIR = BASE_DIR / "data" / "features"
REPORT_DIR = BASE_DIR / "reports" / "features"

FEATURE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 50000
SAMPLE_FRACTION = 0.0441
RANDOM_STATE = 42

print("=" * 65)
print("NUTRICARE AI - FOOD FEATURE ENGINEERING")
print("=" * 65)

# 1. Load patient features

patients = pd.read_csv(
    FEATURE_DIR / "patient_engineered.csv",
    dtype={"user_id": "string"},
    low_memory=False
)

patient_columns = [
    "user_id",
    "age",
    "gender",
    "calculated_bmi",
    "activity_level",
    "fitness_goal",
    "dietary_restrictions",
    "allergies",
    "cuisine_preferences",
    "condition_status_unknown",
    "recorded_condition_count"
]

condition_columns = [
    col for col in patients.columns
    if col.startswith("has_")
]

patient_columns += condition_columns

missing_columns = [
    col for col in patient_columns
    if col not in patients.columns
]

if missing_columns:
    raise ValueError(
        f"Missing patient columns: {missing_columns}"
    )

patients = patients[patient_columns].copy()

if patients["user_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs")

print("Patient profiles:", len(patients))

# 2. Load food catalogue

foods = pd.read_csv(
    INPUT_DIR / "food_nutrition.csv"
)

foods["dish_name"] = (
    foods["dish_name"]
    .astype("string")
    .str.strip()
    .str.lower()
)

# Check whether dishes have multiple cuisines

cuisine_counts = (
    foods.groupby("dish_name")["cuisine_type"]
    .nunique()
)

ambiguous_dishes = set(
    cuisine_counts[cuisine_counts > 1].index
)

# Create one catalogue record per dish

food_catalogue = (
    foods[["dish_name", "cuisine_type"]]
    .dropna(subset=["dish_name"])
    .drop_duplicates(subset=["dish_name"])
    .copy()
)

food_catalogue.loc[
    food_catalogue["dish_name"].isin(
        ambiguous_dishes
    ),
    "cuisine_type"
] = "ambiguous"

print("Unique dishes:", len(food_catalogue))

# 3. Select interaction features

interaction_columns = [
    "interaction_id",
    "user_id",
    "dish_name",
    "timestamp",
    "context_time_of_day",
    "context_day",
    "context_season",
    "ordered"
]

sampled_chunks = []

total_rows = 0
sampled_rows = 0

rng = np.random.default_rng(RANDOM_STATE)

# 4. Sample large interaction dataset

for index, chunk in enumerate(
    pd.read_csv(
        INPUT_DIR / "food_interactions.csv",
        usecols=interaction_columns,
        dtype={
            "user_id": "string",
            "interaction_id": "string"
        },
        chunksize=CHUNK_SIZE
    ),
    start=1
):

    total_rows += len(chunk)

    # Reproducible random sampling

    mask = (
        rng.random(len(chunk)) < SAMPLE_FRACTION
    )

    sample = chunk.loc[mask].copy()

    sampled_rows += len(sample)

    sampled_chunks.append(sample)

    if index % 10 == 0:
        print(
            f"Scanned {total_rows:,} records | "
            f"Sampled {sampled_rows:,}"
        )

if not sampled_chunks:
    raise ValueError("No interaction records found")

interactions = pd.concat(
    sampled_chunks,
    ignore_index=True
)

# 5. Validate target and timestamp

interactions["ordered"] = pd.to_numeric(
    interactions["ordered"],
    errors="coerce"
)

interactions["timestamp"] = pd.to_datetime(
    interactions["timestamp"],
    errors="coerce",
    utc=True
)

interactions = interactions[
    interactions["ordered"].isin([0, 1])
].copy()

interactions = interactions.dropna(
    subset=[
        "user_id",
        "interaction_id",
        "dish_name",
        "timestamp"
    ]
)

interactions["dish_name"] = (
    interactions["dish_name"]
    .astype("string")
    .str.strip()
    .str.lower()
)

interactions = interactions.drop_duplicates(
    subset=["interaction_id"]
)

# 6. Merge patient features

before_merge = len(interactions)

df = interactions.merge(
    patients,
    on="user_id",
    how="inner",
    validate="many_to_one"
)

unmatched_users = before_merge - len(df)

# 7. Merge food catalogue

df = df.merge(
    food_catalogue,
    on="dish_name",
    how="left",
    validate="many_to_one",
    indicator=True
)

unmatched_foods = int(
    df["_merge"].eq("left_only").sum()
)

df["food_catalogue_matched"] = (
    df["_merge"].eq("both").astype(int)
)

df = df.drop(columns=["_merge"])

df["cuisine_type"] = (
    df["cuisine_type"].fillna("unknown")
)

# 8. Create cyclical time features

hour = pd.to_numeric(
    df["context_time_of_day"],
    errors="coerce"
)

hour = hour.where(hour.between(0, 23))

df["hour_sin"] = np.sin(
    2 * np.pi * hour / 24
)

df["hour_cos"] = np.cos(
    2 * np.pi * hour / 24
)

# 9. Preserve data provenance

df["ordered"] = df["ordered"].astype(int)
df["is_synthetic"] = True
df["data_source"] = "NutriRecIndia19M"

if df.empty:
    raise ValueError("No usable feature records")

# 10. Save feature dataset

output_file = (
    FEATURE_DIR / "model1_food_features.csv"
)

df.to_csv(output_file, index=False)

# 11. Save feature summary

feature_summary = pd.DataFrame({
    "column": df.columns,
    "data_type": df.dtypes.astype(str).values,
    "missing_values": df.isna().sum().values
})

feature_summary.to_csv(
    REPORT_DIR / "model1_feature_summary.csv",
    index=False
)

# 12. Save preparation report

summary = pd.DataFrame([{
    "total_interactions_scanned": total_rows,
    "sampled_interactions": sampled_rows,
    "final_feature_rows": len(df),
    "total_columns": len(df.columns),
    "unique_users": df["user_id"].nunique(),
    "unique_dishes": df["dish_name"].nunique(),
    "unmatched_users": unmatched_users,
    "unmatched_food_records": unmatched_foods,
    "ambiguous_dishes": len(ambiguous_dishes),
    "ordered_count": int(df["ordered"].eq(1).sum()),
    "not_ordered_count": int(df["ordered"].eq(0).sum())
}])

summary.to_csv(
    REPORT_DIR / "model1_preparation_summary.csv",
    index=False
)

# 13. Final results

print("\n" + "=" * 65)
print("FINAL MODEL 1 FEATURE SUMMARY")
print("=" * 65)

print(summary.to_string(index=False))

print("\nTARGET DISTRIBUTION")
print(df["ordered"].value_counts().to_string())

print("\nTARGET PERCENTAGE")
print(
    (df["ordered"].value_counts(normalize=True) * 100)
    .round(2)
    .to_string()
)

print("\nFEATURE COLUMNS")

for index, col in enumerate(df.columns, 1):
    print(f"{index}. {col}")

print("\nSaved dataset:", output_file)
print("Reports saved in:", REPORT_DIR)

print("\nFOOD FEATURE ENGINEERING COMPLETED")
