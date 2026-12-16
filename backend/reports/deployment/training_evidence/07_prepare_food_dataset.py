
from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE_DIR / "data" / "cleaned" /
    "meal_logs_cleaned.csv"
)

OUTPUT_DIR = BASE_DIR / "data" / "ml_ready"
REPORT_DIR = BASE_DIR / "reports" / "preprocessing"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 50000

print("=" * 60)
print("NUTRICARE AI - FOOD DATASET PREPARATION")
print("=" * 60)

# 1. Select required columns

group_columns = [
    "dish_name",
    "cuisine_type",
    "meal_occasion"
]

nutrition_columns = [
    "estimated_calories",
    "estimated_protein_g",
    "estimated_carbs_g",
    "estimated_fat_g",
    "estimated_fiber_g"
]

selected_columns = (
    group_columns +
    nutrition_columns +
    ["portion_multiplier", "gi_score"]
)

# 2. Verify columns

available_columns = pd.read_csv(
    INPUT_FILE, nrows=0
).columns.tolist()

missing_columns = [
    col for col in selected_columns
    if col not in available_columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )

# 3. Initialize processing

total_rows = 0
valid_rows = 0
invalid_rows = 0
aggregated_chunks = []

# 4. Process meal records

for index, chunk in enumerate(
    pd.read_csv(
        INPUT_FILE,
        usecols=selected_columns,
        chunksize=CHUNK_SIZE
    ),
    start=1
):

    total_rows += len(chunk)

    # Standardize food names and categories

    for col in group_columns:
        chunk[col] = (
            chunk[col]
            .astype("string")
            .str.strip()
            .str.lower()
            .replace("", pd.NA)
        )

    # Convert nutrition columns to numbers

    numeric_columns = nutrition_columns + [
        "portion_multiplier",
        "gi_score"
    ]

    for col in numeric_columns:
        chunk[col] = pd.to_numeric(
            chunk[col], errors="coerce"
        )

        chunk[col] = chunk[col].replace(
            [np.inf, -np.inf], np.nan
        )

    # Validate records

    before = len(chunk)

    chunk = chunk.dropna(
        subset=selected_columns
    ).copy()

    chunk = chunk[
        chunk["portion_multiplier"] > 0
    ]

    chunk = chunk[
        chunk["gi_score"].between(0, 100)
    ]

    for col in nutrition_columns:
        chunk = chunk[chunk[col] >= 0]

    # Normalize nutrition to reference portion
    # Assuming estimated nutrients are portion-scaled

    for col in nutrition_columns:
        chunk[col] = (
            chunk[col] /
            chunk["portion_multiplier"]
        )

    invalid_rows += before - len(chunk)
    valid_rows += len(chunk)

    # 5. Aggregate food nutrition

    chunk["meal_count"] = 1

    aggregation_columns = (
        nutrition_columns +
        ["gi_score", "meal_count"]
    )

    grouped = (
        chunk.groupby(group_columns)[
            aggregation_columns
        ]
        .sum()
        .reset_index()
    )

    aggregated_chunks.append(grouped)

    if index % 10 == 0:
        print(
            f"Processed {total_rows:,} records"
        )

# 6. Combine aggregated records

if not aggregated_chunks or valid_rows == 0:
    raise ValueError("No valid food records found")

food_df = pd.concat(
    aggregated_chunks,
    ignore_index=True
)

food_df = (
    food_df.groupby(group_columns)
    .sum(numeric_only=True)
    .reset_index()
)

# 7. Calculate weighted average nutrition

for col in nutrition_columns + ["gi_score"]:
    food_df[col] = (
        food_df[col] /
        food_df["meal_count"]
    ).round(2)

# 8. Rename nutrition columns

food_df = food_df.rename(columns={
    "estimated_calories": "calories",
    "estimated_protein_g": "protein_g",
    "estimated_carbs_g": "carbs_g",
    "estimated_fat_g": "fat_g",
    "estimated_fiber_g": "fiber_g"
})

# 9. Generate food identifiers

food_df = food_df.sort_values(
    group_columns
).reset_index(drop=True)

food_df.insert(
    0,
    "food_id",
    [
        f"FOOD_{i:05d}"
        for i in range(1, len(food_df) + 1)
    ]
)

# 10. Add data provenance

food_df["is_synthetic"] = True
food_df["data_source"] = "NutriRecIndia19M"
food_df["nutrition_verified"] = False

# 11. Save food dataset

output_file = OUTPUT_DIR / "food_nutrition.csv"

food_df.to_csv(
    output_file,
    index=False
)

# 12. Generate summary report

summary = pd.DataFrame([{
    "total_meal_records": total_rows,
    "valid_records": valid_rows,
    "invalid_records_excluded": invalid_rows,
    "unique_dishes": food_df["dish_name"].nunique(),
    "food_catalogue_rows": len(food_df),
    "unique_cuisines": food_df["cuisine_type"].nunique(),
    "meal_categories": food_df["meal_occasion"].nunique()
}])

summary.to_csv(
    REPORT_DIR / "food_preparation_summary.csv",
    index=False
)

# 13. Display final results

print("\n" + "=" * 60)
print("FINAL FOOD DATASET SUMMARY")
print("=" * 60)

print("Total meal records:", total_rows)
print("Valid records:", valid_rows)
print("Invalid records excluded:", invalid_rows)

print(
    "Unique dishes:",
    food_df["dish_name"].nunique()
)

print("Food catalogue rows:", len(food_df))

print(
    "Unique cuisines:",
    food_df["cuisine_type"].nunique()
)

print("\nMEAL CATEGORY DISTRIBUTION")

print(
    food_df["meal_occasion"]
    .value_counts()
    .to_string()
)

print("\nSAMPLE FOOD DATA")
print(food_df.head(5).to_string(index=False))

print("\nSaved dataset:", output_file)
print("Reports saved in:", REPORT_DIR)

print("\nFOOD DATASET PREPARATION COMPLETED")
