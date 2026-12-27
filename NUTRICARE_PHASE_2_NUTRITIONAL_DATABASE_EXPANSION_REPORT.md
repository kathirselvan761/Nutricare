# NutriCare AI – Phase 2: Nutritional Food Database Expansion Report

## 1. Executive Summary
Expanded the NutriCare Nutritional Recommendation Engine food database from **18 to 36 verified foods** (+18 new regional foods), prioritizing **South Indian staples** (12 new South Indian foods) alongside **West, East, and North Indian regional dishes** (6 new foods). All records are stored in `backend/app/data/ifct_nutritional_foods.json` and idempotently seeded into Supabase PostgreSQL via `ensure_verified_foods_seeded(db)` without re-running `007_nutritional_engine.sql` or modifying existing tables.

---

## 2. Modified & Added Files
1. `backend/app/data/ifct_nutritional_foods.json`
   - Added 18 verified Indian regional food records (`IFCT-BRK-005` through `IFCT-DIN-007`).
2. `backend/app/routers/nutrition.py`
   - Added optional `cuisine` query parameter (`ilike`) to `GET /api/nutrition/foods` for regional food retrieval while preserving full backward compatibility.
3. `backend/tests/test_nutritional_database_expansion.py` (new)
   - Added tests verifying 36 seeded verified foods, idempotent re-seeding, regional filtering (`South Indian`, `West Indian`, `East Indian`), strict allergen exclusion (`Dairy`, `Mustard`, `Fish`, `Eggs`, `Gluten`), and `Vegan` dietary filtering.

*(Authentication, role permissions, doctor recommendations, patient recommendations, and `ML_RESEARCH_INFERENCE_ENABLED=false` research-only ML workflows remain completely untouched.)*

---

## 3. Verified Foods Added (18 New Records)

### South Indian Foods (12 Added)
| Code | Food Name | Dietary Category | Meal Categories | Data Source & Reference |
|---|---|---|---|---|
| `IFCT-BRK-005` | Plain Dosa with Mint Chutney | Vegan | Breakfast | IFCT 2017 (ICMR-NIN) – Composite cooked estimate from Parboiled Rice, Black Gram Dal & Mint Leaves |
| `IFCT-BRK-006` | Pesarattu (Green Moong Dosa) | Vegan | Breakfast, Dinner | IFCT 2017 (ICMR-NIN) – Composite cooked estimate from Whole Green Gram & Raw Rice |
| `IFCT-BRK-007` | Ragi Mudde (Finger Millet Ball) with Sambar | Vegan | Lunch, Dinner | IFCT 2017 (ICMR-NIN) – Finger Millet (Ragi) & Red Gram Dal Composite Reference |
| `IFCT-BRK-008` | Vegetable Upma (Semolina) | Vegan | Breakfast, Evening Snack | IFCT 2017 (ICMR-NIN) – Composite cooked estimate from Wheat Semolina & Vegetables |
| `IFCT-BRK-009` | Ven Pongal (Rice-Moong Dal Savory Porridge) | Vegetarian | Breakfast | IFCT 2017 (ICMR-NIN) – Composite cooked estimate from Raw Rice, Green Gram Dal & Ghee |
| `IFCT-MSN-005` | Sundal (Steamed Chickpea Tempered Snack) | Vegan | Morning Snack, Evening Snack | IFCT 2017 (ICMR-NIN) – Bengal Gram / Chickpea (Kabuli Chana) & Coconut Reference |
| `IFCT-MSN-006` | Spiced Buttermilk (Neer Mor) | Vegetarian | Morning Snack, Evening Snack | IFCT 2017 (ICMR-NIN) – Curd (Cow Milk) Diluted Beverage Composite Reference |
| `IFCT-LUN-006` | Curd Rice (Thayir Sadam) with Pomegranate | Vegetarian | Lunch, Dinner | IFCT 2017 (ICMR-NIN) – Composite cooked estimate from Parboiled Rice, Curd & Pomegranate |
| `IFCT-LUN-007` | Vegetable Avial with Red Matta Rice | Vegan | Lunch | IFCT 2017 (ICMR-NIN) – Composite cooked estimate from Red Rice, Mixed Vegetables & Fresh Coconut |
| `IFCT-LUN-008` | Kootu (Snake Gourd & Chana Dal Stew) with Brown Rice | Vegan | Lunch, Dinner | IFCT 2017 (ICMR-NIN) – Snake Gourd, Bengal Gram Dal & Brown Rice Composite Reference |
| `IFCT-DIN-004` | Appam with Vegetable Stew (Coconut Milk) | Vegan | Breakfast, Dinner | IFCT 2017 (ICMR-NIN) – Composite cooked estimate from Raw Rice, Coconut Milk & Mixed Vegetables |
| `IFCT-DIN-005` | Kerala Fish Curry (Meen Curry) with Steamed Red Rice | Pescatarian | Lunch, Dinner | IFCT 2017 (ICMR-NIN) – Marine Fish (Sardine/Mackerel) & Red Rice Composite Reference |

### West, East & North Indian Regional Foods (6 Added)
| Code | Food Name | Cuisine | Dietary Category | Meal Categories | Data Source & Reference |
|---|---|---|---|---|---|
| `IFCT-BRK-010` | Kanda Poha with Green Peas | West Indian | Vegan | Breakfast, Evening Snack | IFCT 2017 (ICMR-NIN) – Rice Flakes (Poha) & Green Peas Composite Reference |
| `IFCT-BRK-011` | Methi Thepla (Fenugreek Whole Wheat Flatbread) | West Indian | Vegetarian | Breakfast, Evening Snack | IFCT 2017 (ICMR-NIN) – Whole Wheat Flour & Fenugreek Leaves Composite Reference |
| `IFCT-ESN-003` | Steamed Khaman Dhokla | West Indian | Vegan | Morning Snack, Evening Snack | IFCT 2017 (ICMR-NIN) – Bengal Gram Flour (Besan) Steamed Composite Reference |
| `IFCT-LUN-009` | Masoor Dal with Steamed Rice & Begun Bhaja | East Indian | Vegan | Lunch, Dinner | IFCT 2017 (ICMR-NIN) – Red Lentil, Parboiled Rice & Brinjal Reference |
| `IFCT-DIN-006` | Egg Bhurji (Spiced Scrambled Eggs) with Whole Wheat Roti | North Indian | Eggetarian | Breakfast, Dinner | IFCT 2017 & USDA FoodData Central – USDA FDC #171287 (Whole Egg) + IFCT 2017 Whole Wheat & Vegetables |
| `IFCT-DIN-007` | Tandoori Chicken (Skinless) with Mint Salad | North Indian | Non-Vegetarian | Lunch, Dinner | USDA FoodData Central & IFCT 2017 – USDA FDC #171477 (Chicken Breast) + IFCT 2017 Curd & Salad Vegetables |

---

## 4. Test & Live Regression Results
- **Backend `pytest -v`:** **`133 passed, 0 failed`** (`2m 11s`) — includes all 3 new tests in `backend/tests/test_nutritional_database_expansion.py`.
- **Android `.\gradlew.bat testDebugUnitTest assembleDebug`:** **`BUILD SUCCESSFUL`** (`1m 41s`).
- **Live FastAPI & Supabase PostgreSQL Regression (`http://127.0.0.1:8000`):**
  - `GET /api/nutrition/engine/status` -> `200`, `verified_food_count: 36`
  - `GET /api/nutrition/foods?cuisine=South Indian` -> `200`, `14` matching records returned
  - `POST /api/patients/me/nutritional-analysis` (Vegetarian + Peanut allergy + `south_indian` preference) -> `201`, `15` eligible suggestions including `Pesarattu (Green Moong Dosa)`, `Steamed Idli with Sambar`, `Sundal (Steamed Chickpea Tempered Snack)`, `Steamed Khaman Dhokla`
  - Temporary test user cleaned up (`CLEANED_PHASE2_USER: 1`).

---

## 5. Methodology & Remaining Limitations
- **Composite Dish Estimation:** IFCT 2017 and USDA FoodData Central primarily publish raw single-ingredient nutrient tables. Cooked multi-ingredient Indian dishes in this expansion use transparent portion-weighted composite estimates from those reference tables, explicitly labeled in each record's `source_reference`.
- **Sodium & Preparation Variability:** Home and restaurant preparation varies significantly in added salt and oil; `sodium_mg` values assume moderate home-cooked salt levels. Clinician review (`requires_professional_review`) remains enforced whenever medical conditions are recorded.
- **Non-Clinical Scope:** The Nutritional Recommendation Engine remains a structured decision-support tool, and ML research workflows remain strictly `RESEARCH_ONLY` (`ML_RESEARCH_INFERENCE_ENABLED=false`).
