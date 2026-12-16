
from pathlib import Path
import pandas as pd
import sqlite3

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE_DIR / "data" / "cleaned" /
    "interactions_cleaned.csv"
)

OUTPUT_DIR = BASE_DIR / "data" / "ml_ready"
REPORT_DIR = BASE_DIR / "reports" / "preprocessing"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 50000

print("=" * 60)
print("NUTRICARE AI - INTERACTION PREPARATION")
print("=" * 60)

# 1. Load valid user IDs

patients = pd.read_csv(
    OUTPUT_DIR / "patient_features.csv",
    dtype={"user_id": str}
)

valid_users = set(patients["user_id"].dropna())

# 2. Select required columns

selected_columns = [
    "interaction_id",
    "user_id",
    "dish_name",
    "timestamp",
    "context_time_of_day",
    "context_day",
    "context_season",
    "action",
    "final_ordered"
]

# 3. Initialize temporary duplicate tracker

db_file = OUTPUT_DIR / "interaction_check_temp.db"

if db_file.exists():
    db_file.unlink()

conn = sqlite3.connect(db_file)

conn.execute("""
CREATE TABLE seen_ids (
    interaction_id TEXT PRIMARY KEY
)
""")

output_file = OUTPUT_DIR / "food_interactions.csv"
temp_file = OUTPUT_DIR / "food_interactions_temp.csv"

total_rows = 0
valid_rows = 0
invalid_rows = 0
duplicate_rows = 0

action_counts = {}
target_counts = {}

first_chunk = True

try:

    # 4. Process interaction records

    for index, chunk in enumerate(
        pd.read_csv(
            INPUT_FILE,
            usecols=selected_columns,
            dtype="string",
            chunksize=CHUNK_SIZE
        ),
        start=1
    ):

        total_rows += len(chunk)
        before = len(chunk)

        for col in selected_columns:
            chunk[col] = chunk[col].str.strip()

        chunk["dish_name"] = (
            chunk["dish_name"].str.lower()
        )

        chunk["action"] = (
            chunk["action"].str.lower()
        )

        # 5. Convert prediction target

        chunk["ordered"] = (
            chunk["final_ordered"]
            .str.lower()
            .map({
                "true": 1,
                "false": 0,
                "1": 1,
                "0": 0
            })
        )

        chunk["timestamp"] = pd.to_datetime(
            chunk["timestamp"],
            errors="coerce"
        )

        chunk["context_time_of_day"] = pd.to_numeric(
            chunk["context_time_of_day"],
            errors="coerce"
        )

        chunk["context_day"] = pd.to_numeric(
            chunk["context_day"],
            errors="coerce"
        )

        # 6. Validate records

        chunk = chunk.dropna(
            subset=selected_columns + ["ordered"]
        )

        chunk = chunk[
            chunk["user_id"].isin(valid_users)
        ]

        chunk = chunk[
            chunk["action"].isin(
                ["skip", "click", "order"]
            )
        ]

        chunk = chunk[
            chunk["context_time_of_day"].between(0, 23)
        ]

        chunk = chunk[
            chunk["dish_name"].ne("") &
            chunk["interaction_id"].ne("")
        ]

        invalid_rows += before - len(chunk)

        # 7. Check duplicate interaction IDs
        # Includes duplicates across chunks

        keep = []

        for interaction_id in chunk["interaction_id"]:

            cursor = conn.execute(
                "INSERT OR IGNORE INTO seen_ids VALUES (?)",
                (str(interaction_id),)
            )

            keep.append(cursor.rowcount == 1)

        conn.commit()

        duplicate_rows += len(keep) - sum(keep)

        chunk = chunk.loc[keep].copy()

        # 8. Final target and provenance

        chunk["ordered"] = (
            chunk["ordered"].astype(int)
        )

        chunk = chunk.drop(
            columns=["final_ordered"]
        )

        chunk["is_synthetic"] = True
        chunk["data_source"] = "NutriRecIndia19M"

        valid_rows += len(chunk)

        # 9. Collect distribution statistics

        for key, value in (
            chunk["action"].value_counts().items()
        ):
            action_counts[key] = (
                action_counts.get(key, 0) + int(value)
            )

        for key, value in (
            chunk["ordered"].value_counts().items()
        ):
            target_counts[key] = (
                target_counts.get(key, 0) + int(value)
            )

        # 10. Save processed records

        chunk.to_csv(
            temp_file,
            mode="w" if first_chunk else "a",
            header=first_chunk,
            index=False
        )

        first_chunk = False

        if index % 10 == 0:
            print(f"Processed {total_rows:,} records")

    if valid_rows == 0:
        raise ValueError("No valid interactions found")

    temp_file.replace(output_file)

finally:

    conn.close()

    if db_file.exists():
        db_file.unlink()

# 11. Generate report

summary = pd.DataFrame([{
    "total_input_rows": total_rows,
    "valid_output_rows": valid_rows,
    "invalid_rows": invalid_rows,
    "duplicate_ids_removed": duplicate_rows,
    "ordered_count": target_counts.get(1, 0),
    "not_ordered_count": target_counts.get(0, 0)
}])

summary.to_csv(
    REPORT_DIR / "interaction_summary.csv",
    index=False
)

print("\nFINAL INTERACTION SUMMARY")
print(summary.to_string(index=False))

print("\nACTION DISTRIBUTION")

for action, count in action_counts.items():
    print(action, ":", count)

print("\nTARGET DISTRIBUTION")

for target, count in target_counts.items():
    print(target, ":", count)

print("\nSaved dataset:", output_file)

print("\nINTERACTION PREPARATION COMPLETED")
