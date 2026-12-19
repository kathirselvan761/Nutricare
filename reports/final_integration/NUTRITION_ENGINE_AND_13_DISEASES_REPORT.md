# Nutrition Engine & 13-Disease Knowledge Coverage Report

- Recommendation engine unit suite: **35 tests OK** (`0` failures).
- All 13 canonical disease IDs (`type2_diabetes`, `prediabetes`, `hypertension`, `masld`, `obesity`, `high_cholesterol`, `cardiovascular_disease`, `anemia`, `hypothyroidism`, `hyperthyroidism`, `pcos`, `ibs`, `chronic_kidney_disease`) verified via live `POST /api/nutrition/explain-disease` returning `status = GENERAL_INFORMATION`, `medlineplus.gov` citation, and `clinical_use_allowed = false`.
- Unsupported condition (`NonExistent Condition XYZ`) verified returning `INSUFFICIENT_EVIDENCE` fail-closed.
