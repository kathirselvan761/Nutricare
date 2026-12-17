
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
EDA_DIR = BASE_DIR / "reports" / "eda"
REPORT_DIR = BASE_DIR / "reports" / "quality"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

DATASETS = [
    "users",
    "meal_logs",
    "interactions",
    "user_weekly_context",
    "health_outcomes"
]

CHUNK_SIZE = 50000

print("=" * 60)
print("NUTRICARE AI - DATA QUALITY ANALYSIS")
print("=" * 60)

# STEP 1 - Missing value analysis

for name in DATASETS:

    print(f"\nDataset: {name}")

    report = pd.read_csv(
        EDA_DIR / f"{name}_columns.csv"
    )

    missing = report[
        report["missing_values"] > 0
    ].sort_values(
        "missing_percentage",
        ascending=False
    )

    if missing.empty:
        print("No missing values")
    else:
        print(missing.to_string(index=False))

    missing.to_csv(
        REPORT_DIR / f"{name}_missing.csv",
        index=False
    )

# STEP 2 - User profile verification

users = pd.read_csv(RAW_DIR / "users.csv")

print("\n" + "=" * 60)
print("USER PROFILE VERIFICATION")
print("=" * 60)

print("Total user records:", len(users))
print("Exact duplicate rows:", users.duplicated().sum())

if "user_id" not in users.columns:
    raise ValueError("user_id column not found")

print("Missing user IDs:", users["user_id"].isna().sum())

print("Unique users:", users["user_id"].nunique())

print(
    "Duplicate user IDs:",
    users["user_id"].duplicated().sum()
)

valid_user_ids = set(
    users["user_id"].dropna().astype(str)
)

# STEP 3 - Dataset relationship verification

relationship_summary = []

for name in DATASETS:

    if name == "users":
        continue

    file = RAW_DIR / f"{name}.csv"

    columns = pd.read_csv(file, nrows=0).columns

    if "user_id" not in columns:
        print(f"\n{name}: user_id not found")
        continue

    total_rows = 0
    missing_ids = 0
    unmatched_ids = 0

    for chunk in pd.read_csv(
        file,
        usecols=["user_id"],
        dtype={"user_id": str},
        chunksize=CHUNK_SIZE
    ):

        ids = chunk["user_id"]

        total_rows += len(chunk)

        missing_ids += int(ids.isna().sum())

        unmatched_ids += int(
            (
                ids.notna() &
                ~ids.isin(valid_user_ids)
            ).sum()
        )

    relationship_summary.append({
        "dataset": name,
        "total_rows": total_rows,
        "missing_user_ids": missing_ids,
        "unmatched_user_ids": unmatched_ids
    })

relationship_df = pd.DataFrame(
    relationship_summary
)

relationship_df.to_csv(
    REPORT_DIR / "relationship_summary.csv",
    index=False
)

print("\n" + "=" * 60)
print("DATASET RELATIONSHIP SUMMARY")
print("=" * 60)

print(relationship_df.to_string(index=False))

print("\nReports saved in:", REPORT_DIR)
print("DATA QUALITY ANALYSIS COMPLETED")
