
from pathlib import Path
import pandas as pd
import re

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "cleaned"
REPORT_DIR = BASE_DIR / "reports" / "cleaning"

CLEAN_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 50000

DATASETS = [
    "users",
    "meal_logs",
    "interactions",
    "user_weekly_context",
    "health_outcomes"
]

summary = []

def clean_column_name(name):
    name = name.strip().lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")

print("=" * 60)
print("NUTRICARE AI - DATA CLEANING")
print("=" * 60)

for name in DATASETS:

    print(f"\nCleaning: {name}")

    input_file = RAW_DIR / f"{name}.csv"
    output_file = CLEAN_DIR / f"{name}_cleaned.csv"
    temp_file = CLEAN_DIR / f"{name}_temp.csv"

    total_input = 0
    total_output = 0
    duplicates_removed = 0
    first_chunk = True

    try:

        for chunk in pd.read_csv(
            input_file,
            chunksize=CHUNK_SIZE,
            dtype="string"
        ):

            total_input += len(chunk)

            # Standardize column names
            chunk.columns = [
                clean_column_name(col)
                for col in chunk.columns
            ]

            if chunk.columns.duplicated().any():
                raise ValueError(
                    "Duplicate column names after cleaning"
                )

            # Remove unnecessary whitespace
            for col in chunk.columns:
                chunk[col] = chunk[col].str.strip()
                chunk[col] = chunk[col].replace("", pd.NA)

            # User table fits inside one chunk
            if name == "users":
                before = len(chunk)
                chunk = chunk.drop_duplicates()
                duplicates_removed += before - len(chunk)

            # Record data provenance
            chunk["is_synthetic"] = True
            chunk["data_source"] = "NutriRecIndia19M"

            total_output += len(chunk)

            chunk.to_csv(
                temp_file,
                mode="w" if first_chunk else "a",
                header=first_chunk,
                index=False
            )

            first_chunk = False

        if first_chunk:
            raise ValueError("Empty dataset")

        temp_file.replace(output_file)

        summary.append({
            "dataset": name,
            "input_rows": total_input,
            "output_rows": total_output,
            "duplicates_removed": duplicates_removed,
            "status": "SUCCESS"
        })

        print("Input Rows:", total_input)
        print("Output Rows:", total_output)
        print("Duplicates Removed:", duplicates_removed)
        print("Status: SUCCESS")

    except Exception as error:

        if temp_file.exists():
            temp_file.unlink()

        print("Status: FAILED")
        print("Error:", error)

        summary.append({
            "dataset": name,
            "status": "FAILED",
            "error": str(error)
        })

summary_df = pd.DataFrame(summary)

summary_df.to_csv(
    REPORT_DIR / "cleaning_summary.csv",
    index=False
)

print("\n" + "=" * 60)
print("FINAL CLEANING SUMMARY")
print("=" * 60)

print(summary_df.to_string(index=False))

print("\nCleaned datasets:", CLEAN_DIR)
print("Cleaning reports:", REPORT_DIR)
print("DATA CLEANING SCAN FINISHED")
