# NutriCare AI – Part U4.1: Missing ML Evidence Collection Report

## 1. Evidence Inventory & Status Classification

Each required deliverable was searched across the entire `C:\Mini_project\Nutricare` workspace (`backend/deployments/`, `backend/reports/deployment/`, and `md_files/`) before classifying its status:

| # | Required Deliverable | Status | Findings & File Evidence |
|---|---|---|---|
| **1** | **Original upstream generation scripts/specs** for `health_trend`, `bmi_change`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, `compliance_improvement` | **MISSING** | `04_data_cleaning.py` loads `data/raw/health_outcomes.csv` (from external `NutriRecIndia19M`) which already contains these columns. No upstream dataset-generation script or rubric exists in `backend/reports/deployment/training_evidence/`. |
| **2a** | `classification_report.csv` | **MISSING** | `24_optimize_health_model.py` (line 1594) and `26_evaluate_optimized_models.py` (line 1196) generate `classification_report.csv`, but **0 `.csv` files** exist in `backend/reports/` or the workspace. |
| **2b** | `confusion_matrix.csv` | **MISSING** | `24_optimize_health_model.py` (line 1644) and `26_evaluate_optimized_models.py` (line 1211) generate `confusion_matrix.csv`, but neither file was delivered to the workspace. |
| **3a** | Held-out test-set metrics (`test.csv`) | **MISSING** | `model3_health/model_metadata.json` (`test_evaluation_completed: false`) and `health_target_leakage_audit.json` (`test_performance_evaluated: false`, `test_target_labels_read: false`). |
| **3b** | Fresh chronological holdout metrics | **MISSING** | `model3_health/model_metadata.json` (`fresh_holdout_required: true`) and `24_optimize_health_model.py` (`Fresh holdout evaluation: PENDING`). |
| **3c** | Per-class precision, recall, and F1 | **MISSING** | Only aggregate validation metrics (`validation_macro_f1: 0.680141`, `validation_accuracy: 0.915561`, `validation_balanced_accuracy: 0.763065`, `validation_weighted_f1: 0.921697`) are present in `model_metadata.json`. |
| **3d** | Explicit `improving`-class evaluation | **MISSING** | No per-class metrics or confusion-matrix breakdown for class `1` (`improving`) exist in the received files. |
| **4** | Metadata reconciliation (`outperformed_baselines` vs `baseline_passed`) | **VERIFIED** | Reconciled directly from `19_train_health_model.py` (line 794) and `24_optimize_health_model.py` (lines 1550–1558, 1756, 1952). See Section 2. |
| **5** | `improving`-class viability assessment | **PARTIAL** | Training class counts (`42` / `10,543` = `0.40%`) and transition counts are **RECEIVED** (`health_target_leakage_audit.json`), but validation/test `improving` counts and per-class precision/recall/F1 are **MISSING**. See Section 3. |

---

## 2. Metadata Reconciliation (`outperformed_baselines` vs. `baseline_passed`) — **VERIFIED**

In `backend/deployments/model3_health/model_metadata.json`:
- `"outperformed_baselines": false` (line 50)
- `"baseline_passed": true` (line 71)

**Source Code Explanation:**
1. **Baseline Acceptance Criteria (`24_optimize_health_model.py` lines 1550–1558):**
   ```python
   baseline_passed = bool(
       best_validation_f1 > dummy_f1
       and
       best_validation_f1 > persistence_f1
   )
   ```
   A model passes only if its validation **Macro F1** strictly exceeds **both** the Dummy Majority baseline (`0.304167`) and the Persistence baseline (`0.643316`, where `next_quarter_health_trend = current health_trend`).
2. **Why Both Keys Differ in `model_metadata.json`:**
   - `19_train_health_model.py` (line 794) wrote `"outperformed_baselines": false` on the **original** unoptimized model because `original_validation_macro_f1` (`0.622748`) was **below** `persistence_baseline_macro_f1` (`0.643316`).
   - `24_optimize_health_model.py` loaded the original `model_metadata.json`, updated it with `"baseline_passed": true` (because Optuna-optimized `validation_macro_f1 = 0.680141 > 0.643316`), and **did not overwrite** the inherited `"outperformed_baselines": false` field.
   - Therefore, the optimized model **did** pass the baseline Macro F1 criteria on the validation set (`+0.036825` over persistence), and `"outperformed_baselines": false` is a stale field from the pre-optimization model.

---

## 3. `improving`-Class Viability Assessment — **PARTIAL**

- **Observed Training Data (`health_target_leakage_audit.json`):**
  - `improving` (class `1`): **`42` rows out of `10,543`** (**`0.40%`**), compared to `stable` (`8,767`, `83.15%`) and `declining` (`1,734`, `16.45%`).
  - Transition counts: only `14` `improving -> improving`, `17` `declining -> improving`, and `11` `stable -> improving`.
- **Statistical Limitations:**
  - Across `GroupKFold(n_splits=3)` CV, each fold averages only ~`14` `improving` training examples; in a `2,262`-row validation set (~15% user split), `0.40%` corresponds to roughly ~`9` expected `improving` samples (exact count unverified without `classification_report.csv`).
  - A single misclassified `improving` sample causes massive variance in `improving` recall/F1 and heavily swings `validation_macro_f1`.
  - `probability_calibrated` is `false`, and `compute_sample_weight("balanced")` on 42 samples risks overfitting to rare synthetic patterns.
- **Assessment:** **Additional `improving`-class data collection (and/or a fresh holdout with sufficient minority-class support) is required** before any reliable minority-class conclusions or clinical/patient use can be supported.

---

## 4. Leakage Clearance Status
**Health Trend Target Leakage remains UNRESOLVED (`full_leakage_clearance: false`).**
Neither the upstream `NutriRecIndia19M` generation logic for `health_trend` / the 6 base features nor the missing evaluation artifacts (`classification_report.csv`, `confusion_matrix.csv`, `test.csv` evaluation, chronological holdout) are present in the project.
