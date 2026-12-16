
from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split

# =====================================================
# NUTRICARE AI
# STEP 8 - TRAIN / VALIDATION / TEST SPLITTING
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

FEATURE_DIR = BASE_DIR / "data" / "features"
SPLIT_DIR = BASE_DIR / "data" / "splits"
REPORT_DIR = BASE_DIR / "reports" / "splits"

SPLIT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42

print("=" * 65)
print("NUTRICARE AI - DATASET SPLITTING")
print("=" * 65)

# =====================================================
# 1. LOAD MASTER PATIENT PROFILES
# =====================================================

patients = pd.read_csv(
    FEATURE_DIR / "patient_engineered.csv",
    dtype={"user_id": "string"},
    low_memory=False
)

if patients["user_id"].isna().any():
    raise ValueError("Missing patient IDs")

if patients["user_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs")

user_ids = sorted(
    patients["user_id"].unique().tolist()
)

print("\nTotal unique users:", len(user_ids))

# =====================================================
# 2. CREATE 70 / 15 / 15 USER SPLIT
# =====================================================

train_users, temporary_users = train_test_split(
    user_ids,
    test_size=0.30,
    random_state=RANDOM_STATE,
    shuffle=True
)

validation_users, test_users = train_test_split(
    temporary_users,
    test_size=0.50,
    random_state=RANDOM_STATE,
    shuffle=True
)

train_set = set(train_users)
validation_set = set(validation_users)
test_set = set(test_users)

# =====================================================
# 3. VERIFY USER-LEVEL LEAKAGE
# =====================================================

assert not train_set.intersection(validation_set)
assert not train_set.intersection(test_set)
assert not validation_set.intersection(test_set)

assert (
    train_set | validation_set | test_set
) == set(user_ids)

print("\nUSER SPLIT SUMMARY")

print("Training users:", len(train_set))
print("Validation users:", len(validation_set))
print("Testing users:", len(test_set))

print("User overlap: 0")
print("User leakage validation: SUCCESS")

# =====================================================
# 4. SAVE MASTER USER ALLOCATION
# =====================================================

user_mapping = {}

for user in train_users:
    user_mapping[user] = "train"

for user in validation_users:
    user_mapping[user] = "validation"

for user in test_users:
    user_mapping[user] = "test"

allocation = pd.DataFrame({
    "user_id": user_ids,
    "split": [
        user_mapping[user]
        for user in user_ids
    ]
})

allocation.to_csv(
    SPLIT_DIR / "master_user_split.csv",
    index=False
)

# =====================================================
# 5. CONFIGURE ALL THREE MODELS
# =====================================================

model_configs = [
    {
        "name": "model1_food",
        "filename": "model1_food_features.csv",
        "target": "ordered",
        "task": "classification",
        "expected_classes": {0, 1}
    },
    {
        "name": "model2_compliance",
        "filename": "model2_compliance_features.csv",
        "target": "next_week_compliance",
        "task": "regression"
    },
    {
        "name": "model3_health",
        "filename": "model3_health_features.csv",
        "target": "next_quarter_health_trend",
        "task": "classification",
        "expected_classes": {
            "improving",
            "stable",
            "declining"
        }
    }
]

summary_records = []
target_records = []
warnings = []

# =====================================================
# 6. PROCESS EACH MODEL DATASET
# =====================================================

for config in model_configs:

    model_name = config["name"]
    target = config["target"]

    print("\n" + "=" * 65)
    print("PROCESSING:", model_name.upper())
    print("=" * 65)

    input_file = FEATURE_DIR / config["filename"]

    if not input_file.exists():
        raise FileNotFoundError(input_file)

    df = pd.read_csv(
        input_file,
        dtype={"user_id": "string"},
        low_memory=False
    )

    required_columns = ["user_id", target]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{model_name}: Missing columns "
            f"{missing_columns}"
        )

    if df["user_id"].isna().any():
        raise ValueError(
            f"{model_name}: Missing user IDs"
        )

    if df[target].isna().any():
        raise ValueError(
            f"{model_name}: Missing target values"
        )

    # Validate target values

    if config["task"] == "regression":

        df[target] = pd.to_numeric(
            df[target],
            errors="raise"
        )

        if not df[target].between(0, 1).all():
            raise ValueError(
                "Invalid compliance target range"
            )

    else:

        if model_name == "model1_food":
            df[target] = pd.to_numeric(
                df[target],
                errors="raise"
            )

        if not df[target].isin(
            config["expected_classes"]
        ).all():

            raise ValueError(
                f"{model_name}: Invalid target classes"
            )

    print("Original rows:", len(df))
    print("Original columns:", len(df.columns))

    # Assign users to the master split

    df["split"] = df["user_id"].map(
        user_mapping
    )

    unmatched_users = int(
        df["split"].isna().sum()
    )

    if unmatched_users > 0:

        raise ValueError(
            f"{model_name}: "
            f"{unmatched_users} unmatched records"
        )

    # Create model output directory

    model_dir = SPLIT_DIR / model_name

    model_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    model_split_users = {}
    total_saved_rows = 0

    # =================================================
    # 7. SAVE TRAIN / VALIDATION / TEST FILES
    # =================================================

    for split_name in [
        "train",
        "validation",
        "test"
    ]:

        split_df = df.loc[
            df["split"].eq(split_name)
        ].drop(
            columns=["split"]
        ).copy()

        if split_df.empty:

            raise ValueError(
                f"{model_name}: "
                f"{split_name} dataset is empty"
            )

        model_split_users[split_name] = set(
            split_df["user_id"].unique()
        )

        output_file = (
            model_dir / f"{split_name}.csv"
        )

        split_df.to_csv(
            output_file,
            index=False
        )

        total_saved_rows += len(split_df)

        summary_records.append({
            "model": model_name,
            "split": split_name,
            "rows": len(split_df),
            "unique_users":
                split_df["user_id"].nunique(),
            "columns": len(split_df.columns),
            "row_percentage":
                round(len(split_df) / len(df) * 100, 2),
            "target": target
        })

        print(f"\n{split_name.upper()} DATASET")

        print("Rows:", len(split_df))
        print(
            "Unique users:",
            split_df["user_id"].nunique()
        )

        print("Saved:", output_file)

        # =============================================
        # 8. TARGET DISTRIBUTION REPORT
        # =============================================

        if config["task"] == "classification":

            distribution = (
                split_df[target].value_counts()
            )

            print("\nTarget distribution:")
            print(distribution.to_string())

            missing_classes = (
                config["expected_classes"]
                - set(distribution.index)
            )

            if missing_classes:

                message = (
                    f"{model_name} / {split_name}: "
                    f"Missing classes {missing_classes}"
                )

                warnings.append(message)

            for label, count in distribution.items():

                target_records.append({
                    "model": model_name,
                    "split": split_name,
                    "statistic": str(label),
                    "value": int(count),
                    "percentage":
                        round(
                            count / len(split_df) * 100,
                            2
                        )
                })

        else:

            statistics = (
                split_df[target].describe()
            )

            print("\nTarget statistics:")
            print(statistics.to_string())

            for name, value in statistics.items():

                target_records.append({
                    "model": model_name,
                    "split": split_name,
                    "statistic": name,
                    "value": float(value),
                    "percentage": None
                })

        del split_df

    # =================================================
    # 9. VERIFY MODEL SPLIT INTEGRITY
    # =================================================

    assert not model_split_users[
        "train"
    ].intersection(
        model_split_users["validation"]
    )

    assert not model_split_users[
        "train"
    ].intersection(
        model_split_users["test"]
    )

    assert not model_split_users[
        "validation"
    ].intersection(
        model_split_users["test"]
    )

    assert total_saved_rows == len(df)

    print("\nUser overlap: 0")
    print("Row conservation: SUCCESS")
    print("Model split validation: SUCCESS")

    del df

# =====================================================
# 10. SAVE FINAL REPORTS
# =====================================================

summary_df = pd.DataFrame(
    summary_records
)

summary_df.to_csv(
    REPORT_DIR / "dataset_split_summary.csv",
    index=False
)

pd.DataFrame(
    target_records
).to_csv(
    REPORT_DIR / "target_distribution.csv",
    index=False
)

pd.DataFrame({
    "warning": warnings
}).to_csv(
    REPORT_DIR / "split_warnings.csv",
    index=False
)

# =====================================================
# 11. DISPLAY FINAL RESULTS
# =====================================================

print("\n" + "=" * 65)
print("FINAL DATASET SPLIT SUMMARY")
print("=" * 65)

print(
    summary_df.to_string(index=False)
)

print("\nMASTER USER SPLIT")

print(
    allocation["split"]
    .value_counts()
    .to_string()
)

print("\nTotal user overlap: 0")

print("\nWarnings:", len(warnings))

for warning in warnings:
    print("WARNING:", warning)

print("\nDatasets saved in:", SPLIT_DIR)
print("Reports saved in:", REPORT_DIR)

print("\n" + "=" * 65)

if warnings:
    print("DATASET SPLITTING COMPLETED WITH WARNINGS")
    print("Review warnings before model training")
else:
    print("DATASET SPLITTING COMPLETED SUCCESSFULLY")

print("=" * 65)
