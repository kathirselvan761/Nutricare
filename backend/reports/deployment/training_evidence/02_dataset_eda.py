
from pathlib import Path
import pandas as pd

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "raw"
REPORT_DIR = BASE_DIR / "reports" / "eda"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 50000

DATASETS = [
    "users.csv",
    "meal_logs.csv",
    "interactions.csv",
    "user_weekly_context.csv",
    "health_outcomes.csv"
]

summary = []

print("=" * 60)
print("NUTRICARE AI - DATASET EDA")
print("=" * 60)

for filename in DATASETS:

    file = DATA_DIR / filename

    print(f"\nAnalyzing: {filename}")

    if not file.exists():
        print("ERROR: File not found")
        continue

    try:
        total_rows = 0
        missing_counts = None
        data_types = {}

        for chunk in pd.read_csv(
            file,
            chunksize=CHUNK_SIZE,
            low_memory=False
        ):

            total_rows += len(chunk)

            missing = chunk.isnull().sum()

            if missing_counts is None:
                missing_counts = missing
            else:
                missing_counts = missing_counts.add(
                    missing, fill_value=0
                )

            for column in chunk.columns:
                data_types.setdefault(column, set()).add(
                    str(chunk[column].dtype)
                )

        if missing_counts is None:
            print("Empty dataset")
            continue

        column_report = pd.DataFrame({
            "column": missing_counts.index,
            "data_type": [
                ", ".join(sorted(data_types[col]))
                for col in missing_counts.index
            ],
            "missing_values": missing_counts.values,
            "missing_percentage": (
                missing_counts.values /
                max(total_rows, 1) * 100
            ).round(2)
        })

        column_report.to_csv(
            REPORT_DIR / f"{file.stem}_columns.csv",
            index=False
        )

        summary.append({
            "dataset": filename,
            "total_rows": total_rows,
            "total_columns": len(missing_counts),
            "missing_values": int(missing_counts.sum()),
            "size_mb": round(
                file.stat().st_size / 1000000, 2
            ),
            "status": "SUCCESS"
        })

        print("Total Rows:", total_rows)
        print("Total Columns:", len(missing_counts))
        print("Missing Values:", int(missing_counts.sum()))
        print("Status: SUCCESS")

    except Exception as error:
        print("Status: FAILED")
        print("Error:", error)

        summary.append({
            "dataset": filename,
            "status": "FAILED",
            "error": str(error)
        })

summary_df = pd.DataFrame(summary)

summary_df.to_csv(
    REPORT_DIR / "dataset_summary.csv",
    index=False
)

print("\n" + "=" * 60)
print("FINAL DATASET SUMMARY")
print("=" * 60)

print(summary_df.to_string(index=False))

print("\nReports saved in:", REPORT_DIR)
print("EDA SCAN FINISHED")
