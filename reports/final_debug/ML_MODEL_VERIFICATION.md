# ML Model Verification — NutriCare AI

| Model | Algorithm | Task | Features | Live Synthetic Output | Status |
|---|---|---|---|---|---|
| `food_recommendation` | LightGBM | classification | 28 | `0.0` | **PASS** (research-only) |
| `dietary_compliance` | LightGBM | regression | 8 | `0.7203991670914456` | **PASS** (research-only) |
| `health_trend` | XGBoost | classification | 14 | `2.0` | **PASS** (with target-leakage warning) |

- **Security Validations:** `53C` (**35/35 PASS**), `53D` (**16/16 PASS**).
- **Android Visibility:** All 3 models verified directly on the Nothing Phone screen (`photo/06_ML_Predictions/`).
- **Known Limitations:** `health_trend` expects `'health_trend'` as an input feature (target leakage); real-patient rolling/quarterly history, independent holdout, calibration, and clinical approval remain pending. `clinical_use_allowed = false`.
