# =====================================================
# NUTRICARE AI - COMBINED PREDICTION TEST REQUEST
# =====================================================

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = ROOT / "reports" / "deployment"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

# =====================================================
# MODEL 1 - FOOD INPUT
# =====================================================

food_path = REPORT_DIR / "food_test_request.json"

with open(food_path, "r", encoding="utf-8") as file:

    food_request = json.load(file)

food_features = food_request["features"]

# =====================================================
# MODEL 2 - DIETARY COMPLIANCE INPUT
# =====================================================

compliance_features = {

    "health_compliance_rate": 0.78,
    "previous_week_compliance": 0.70,
    "weekly_compliance_change": 0.05,
    "compliance_rolling_3weeks": 0.75,
    "compliance_rolling_4weeks": 0.72,
    "compliance_std_4weeks": 0.08,
    "month": 12,
    "week_of_year": 50
}

# =====================================================
# MODEL 3 - HEALTH TREND INPUT
# =====================================================

health_features = {

    "current_bmi": 26.5,
    "bmi_change": -0.3,
    "condition_severity_change": 0,
    "nutritional_gap_score": 0.25,
    "compliance_rate": 0.78,
    "compliance_improvement": 0.08,
    "previous_quarter_bmi": 26.8,
    "previous_quarter_compliance": 0.70,
    "quarterly_bmi_difference": -0.3,
    "quarterly_compliance_difference": 0.08,
    "bmi_rolling_2quarters": 26.65,
    "compliance_rolling_2quarters": 0.74,
    "quarter": 4,
    "health_trend": "stable"
}

# =====================================================
# FEATURE COUNT VALIDATION
# =====================================================

assert len(food_features) == 28
assert len(compliance_features) == 8
assert len(health_features) == 14

# =====================================================
# COMBINED REQUEST
# =====================================================

combined_request = {

    "synthetic_data": True,

    "food": food_features,

    "compliance": compliance_features,

    "health": health_features
}

output_path = (
    REPORT_DIR / "combined_test_request.json"
)

output_path.write_text(
    json.dumps(combined_request, indent=4),
    encoding="utf-8"
)

# =====================================================
# FINAL SUMMARY
# =====================================================

print("=" * 60)
print("NUTRICARE AI - COMBINED PREDICTION REQUEST")
print("=" * 60)

print("Food features:", len(food_features))

print("Compliance features:", len(compliance_features))

print("Health features:", len(health_features))

print("Total features:", (
    len(food_features)
    + len(compliance_features)
    + len(health_features)
))

print("Synthetic testing: True")

print("Clinical use allowed: False")

print("Request saved:", output_path)

print("=" * 60)

print("COMBINED TEST REQUEST GENERATED SUCCESSFULLY")