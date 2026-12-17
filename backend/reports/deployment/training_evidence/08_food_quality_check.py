
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE_DIR / "data" / "ml_ready" /
    "food_nutrition.csv"
)

REPORT_DIR = BASE_DIR / "reports" / "quality"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT_FILE)

nutrition_columns = [
    "calories",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "gi_score"
]

print("=" * 60)
print("NUTRICARE AI - FOOD NUTRITION QUALITY CHECK")
print("=" * 60)

print("\nTotal food records:", len(df))
print("Unique dishes:", df["dish_name"].nunique())

# 1. Nutrition value variation

print("\nNUTRITION VALUE VARIATION")

for col in nutrition_columns:

    print(
        f"{col}: "
        f"{df[col].nunique()} unique values"
    )

# 2. Repeated nutrition patterns

patterns = (
    df.groupby(nutrition_columns, dropna=False)
    .agg(
        food_records=("dish_name", "size"),
        unique_dishes=("dish_name", "nunique")
    )
    .reset_index()
    .sort_values("food_records", ascending=False)
)

print("\nMOST COMMON NUTRITION PATTERNS")
print(patterns.head(10).to_string(index=False))

# 3. Check suspected default nutrition values

default_mask = (
    (df["calories"] == 250) &
    (df["protein_g"] == 8) &
    (df["carbs_g"] == 35) &
    (df["fat_g"] == 8) &
    (df["fiber_g"] == 3) &
    (df["gi_score"] == 55)
)

default_count = int(default_mask.sum())

default_percentage = (
    default_count / max(len(df), 1) * 100
)

print("\nDEFAULT NUTRITION PATTERN CHECK")

print("Matching food records:", default_count)

print(
    "Matching unique dishes:",
    df.loc[default_mask, "dish_name"].nunique()
)

print(
    "Matching percentage:",
    round(default_percentage, 2), "%"
)

# 4. Missing values

print("\nMISSING NUTRITION VALUES")

print(
    df[nutrition_columns]
    .isna()
    .sum()
    .to_string()
)

# 5. Save quality reports

patterns.to_csv(
    REPORT_DIR / "food_nutrition_patterns.csv",
    index=False
)

df.loc[default_mask].to_csv(
    REPORT_DIR / "suspected_default_nutrition.csv",
    index=False
)

summary = pd.DataFrame([{
    "total_food_records": len(df),
    "unique_dishes": df["dish_name"].nunique(),
    "unique_nutrition_patterns": len(patterns),
    "suspected_default_records": default_count,
    "suspected_default_percentage": round(
        default_percentage, 2
    )
}])

summary.to_csv(
    REPORT_DIR / "food_quality_summary.csv",
    index=False
)

print("\nFINAL FOOD QUALITY SUMMARY")
print(summary.to_string(index=False))

print("\nReports saved in:", REPORT_DIR)

print("\nFOOD QUALITY CHECK COMPLETED")
