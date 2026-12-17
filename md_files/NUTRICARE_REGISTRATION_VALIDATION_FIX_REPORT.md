# NutriCare AI – Patient Registration Validation & Transaction Safety Fix Report

**Status:** PASS (Android & Backend validation, transaction rollback, and live FastAPI + Supabase PostgreSQL verification passed; invalid registration verified on Samsung `RZCXA13QMJM`; valid registration via ADB on `RZCXA13QMJM` blocked by Samsung soft-keyboard focus/clipboard strip covering lower fields)

---

## 1. Root Cause

Tracing the registration flow from `SignupScreen.kt` -> `AuthViewModel.kt` -> `AuthRepository.kt` -> `POST /api/auth/register` (`backend/app/routers/auth.py` & `backend/app/schemas/auth.py`) -> PostgreSQL `users` table identified two gaps:

1. **Backend Schema Gap (`backend/app/schemas/auth.py`):** `AuthRegisterRequest` used a permissive `EMAIL_REGEX` (`^[^@\s]+@[^@\s]+\.[^@\s]+$`), accepted 1-character names with digits/symbols, and only checked `min_length=8, max_length=128` for password without enforcing the NutriCare registration policy (8–12 chars, no whitespace, uppercase, lowercase, digit, special character). Any direct API call or older client bypassing Android validation could insert a user record with a weak password or invalid local-part email.
2. **Backend Transaction Safety (`backend/app/routers/auth.py`):** `register_patient` flushed the `User` row and only caught `IntegrityError`; any non-`IntegrityError` exception raised during `_issue_session_for_user` or `_build_profile_response` before `db.commit()` lacked an explicit `except Exception: db.rollback()` guard.

*(Note: Android `AuthViewModel.signup()` already runs `NameValidator`, `EmailValidator`, `PasswordValidator.validateNewPassword()`, and `PasswordValidator.validateConfirmPassword()` before calling `AuthRepository.register()`, and `SignupScreen.kt` disables the `Sign Up` button while `signupLoading` is true.)*

---

## 2. Files Modified

### Backend
- `backend/app/schemas/auth.py`: Added `validate_nutricare_email`, `validate_nutricare_name`, and `validate_nutricare_registration_password` to `AuthRegisterRequest` (while keeping `AuthLoginRequest` unchanged so existing users can log in).
- `backend/app/routers/auth.py`: Added explicit `except Exception: db.rollback()` around `register_patient` transaction operations.
- `backend/tests/test_auth.py`: Updated synthetic test passwords to policy-compliant values and added `test_registration_validation_rejects_invalid_and_creates_no_user` and `test_registration_rolls_back_user_if_session_creation_fails`.
- `backend/tests/test_admin_auth.py`, `test_doctor_patient_research_access.py`, `test_doctor_portal.py`, `test_doctor_recommendations.py`, `test_food_local_e2e.py`, `test_patient_recommendations.py`, `test_three_role_assignment_e2e.py`: Aligned synthetic patient test names/passwords with the strict registration policy.

### Android
- `app/src/main/java/com/example/nutricare/data/AuthRepository.kt`: Updated HTTP `422` registration/auth message to reflect the 8–12 character complexity policy.
- `app/src/test/java/com/example/nutricare/InputValidationUnitTest.kt`: Added `authViewModel_invalidSignup_doesNotCallApi_andPreservesEmail` verifying zero `MockWebServer` requests on invalid password (`abc`), mismatched confirmation, and invalid email.

---

## 3. Android Validation Results

- **Invalid Password (`abc`, `Abc123!`), Invalid Email (`invalid-email`), Mismatched Confirm Password:**
  - `AuthViewModel.signup()` stops immediately, sets per-field error messages, preserves `signupEmail` and other non-sensitive inputs, does **not** navigate, and sends **0** HTTP requests (`MockWebServer.requestCount == 0`).
  - `SignupScreen.kt` disables `Sign Up` (`enabled = !viewModel.signupLoading`) and `AuthViewModel.signup()` guards `if (signupLoading) return`.

---

## 4. Backend Validation & Transaction Rollback Results

Verified via `pytest` (`test_auth.py`) AND live HTTP against `http://127.0.0.1:8000` + Supabase PostgreSQL (`SessionLocal`):

| Scenario | Email | Password | Expected | Observed (Pytest & Live Supabase) |
|---|---|---|---|---|
| 1 | `valid@gmail.com` | `abc` | Reject (`422`), 0 DB rows | **PASS** (`422`, 0 rows) |
| 2 | `valid@gmail.com` | `Abc123!` | Reject (`422`), 0 DB rows | **PASS** (`422`, 0 rows) |
| 3 & 4 | `MAHI@GMAIL.COM` / `REGTEST_UPPER_*@GMAIL.COM` | `Abcdef12!` | Accept (`200`), store lowercase | **PASS** (`200`, 1 lowercase row) |
| 5 | `invalid-email` | `Abcdef12!` | Reject (`422`), 0 DB rows | **PASS** (`422`, 0 rows) |
| 6 | `12345@gmail.com` | `Abcdef12!` | Reject (`422`), 0 DB rows | **PASS** (`422`, 0 rows) |
| 7 | Duplicate email | `Abcdef12!` | Reject (`409`), preserve existing | **PASS** (`409`, count remains 1) |
| Rollback | `rollback@gmail.com` | `Abcdef12!` (simulated session failure) | Rollback `User`, HTTP `500`, 0 DB rows | **PASS** (`500`, 0 rows) |

All temporary live Supabase test records were deleted after verification; existing patient accounts were untouched.

---

## 5. Automated Test Results

- **Backend (`.\venv\Scripts\python.exe -m pytest -v`):** **120 passed, 0 failed** (3 deprecation warnings).
- **Android (`.\gradlew.bat assembleDebug testDebugUnitTest --tests InputValidationUnitTest --tests AuthIntegrationTest`):** **BUILD SUCCESSFUL in 1m 58s**.

---

## 6. Physical Device Test Results (`RZCXA13QMJM` – Samsung SM-A356E)

- **APK Install (`adb -s RZCXA13QMJM install -r app-debug.apk`) + `adb reverse tcp:8000 tcp:8000`:** **PASS**.
- **Invalid Registration (`SignupScreen`):** **PASS** — inline error messages displayed (`Password must be at most 12 characters.`, `Password must include at least one uppercase letter.`, `Password must include at least one number.`, `Password must include at least one special character.`, `Email address must contain exactly one @ symbol.`), screen stayed on `Create your account`, and Logcat (`NutriCareNet`) showed **zero** network requests.
- **Valid Registration via ADB Tap:** **NOT TESTED** cleanly via ADB because the Samsung soft keyboard + clipboard suggestion bar covered the lower `EditText` coordinates (`1444` / `1723`), causing ADB taps to hit the IME clipboard strip instead of the Password/Confirm Password fields. (The exact `POST /api/auth/register` + PostgreSQL insertion path was verified directly against the live FastAPI + Supabase server.)
