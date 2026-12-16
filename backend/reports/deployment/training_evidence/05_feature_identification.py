
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

CLEAN_DIR = BASE_DIR / "data" / "cleaned"
EDA_DIR = BASE_DIR / "reports" / "eda"
REPORT_DIR = BASE_DIR / "reports" / "features"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

DATASETS = [
    "users",
    "meal_logs",
    "interactions",
    "user_weekly_context",
    "health_outcomes"
]

SAMPLE_SIZE = 10000

all_features = []

print("=" * 70)
print("NUTRICARE AI - FEATURE IDENTIFICATION")
print("=" * 70)

for name in DATASETS:

    print("\n" + "=" * 70)
    print("DATASET:", name.upper())
    print("=" * 70)

    file = CLEAN_DIR / f"{name}_cleaned.csv"

    if not file.exists():
        print("File not found:", file)
        continue

    df = pd.read_csv(
        file,
        nrows=SAMPLE_SIZE,
        low_memory=False
    )

    eda_file = EDA_DIR / f"{name}_columns.csv"

    missing_map = {}

    if eda_file.exists():

        eda = pd.read_csv(eda_file)

        missing_map = dict(zip(
            eda["column"],
            eda["missing_percentage"]
        ))

    features = []

    for column in df.columns:

        unique_values = df[column].dropna().unique()

        sample_values = ", ".join(
            str(value)[:100]
            for value in unique_values[:5]
        )

        feature = {
            "dataset": name,
            "column": column,
            "sample_data_type": str(df[column].dtype),
            "sample_unique_count": len(unique_values),
            "sample_missing_values": int(
                df[column].isna().sum()
            ),
            "raw_missing_percentage": missing_map.get(
                column, None
            ),
            "sample_values": sample_values
        }

        features.append(feature)
        all_features.append(feature)

        print(
            f"{column} | "
            f"Type: {df[column].dtype} | "
            f"Examples: {sample_values}"
        )

    feature_df = pd.DataFrame(features)

    feature_df.to_csv(
        REPORT_DIR / f"{name}_features.csv",
        index=False
    )

    print("\nTotal Columns:", len(df.columns))
    print("Status: SUCCESS")

master_df = pd.DataFrame(all_features)

master_df.to_csv(
    REPORT_DIR / "master_feature_list.csv",
    index=False
)

print("\n" + "=" * 70)
print("FINAL FEATURE SUMMARY")
print("=" * 70)

if not master_df.empty:

    print(
        master_df.groupby("dataset")["column"]
        .count()
        .to_string()
    )

print("\nTotal features:", len(master_df))
print("Reports saved in:", REPORT_DIR)
print("FEATURE IDENTIFICATION FINISHED")
