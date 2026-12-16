
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

print("=" * 60)
print("NUTRICARE AI - DATASET VERIFICATION")
print("=" * 60)

files = sorted([
    file for file in DATA_DIR.rglob("*")
    if file.is_file()
    and file.suffix.lower() in [".csv", ".parquet"]
])

print("Total dataset files:", len(files))

if not files:
    print("No dataset files found.")

for file in files:
    print("\n" + "=" * 60)
    print("File:", file.name)
    print("Path:", file.relative_to(BASE_DIR))
    print("Size:", round(file.stat().st_size / 1048576, 2), "MB")

    try:
        if file.suffix.lower() == ".parquet":
            pf = pq.ParquetFile(file)
            rows = pf.metadata.num_rows
            columns = pf.schema_arrow.names
        else:
            columns = pd.read_csv(file, nrows=0).columns.tolist()
            rows = sum(
                len(chunk)
                for chunk in pd.read_csv(file, chunksize=100000)
            )

        print("Total Rows:", rows)
        print("Total Columns:", len(columns))

        print("\nColumn Names:")
        for i, column in enumerate(columns, 1):
            print(f"{i}. {column}")

        print("Status: SUCCESS")

    except Exception as error:
        print("Status: FAILED")
        print("Error:", error)

print("\nDATASET VERIFICATION FINISHED")
