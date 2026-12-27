# NutriCare AI – Phase 3: Physical Android Device Testing & Full Regression Report

## 1. Test Device & Environment
- **Physical Device:** Samsung Galaxy A35 5G (`SM_A356E`, serial `RZCXA13QMJM`)
- **Wi-Fi Network:** `SunPainting_Gobi 2` (Device IP `192.168.1.4`, Host IP `192.168.1.5`)
- **Backend:** Local FastAPI (`uvicorn app.main:app --host 0.0.0.0 --port 8000`) connected to Supabase PostgreSQL; external Render backend (`https://nutricare-dgff.onrender.com/health`) also verified `HTTP 200 {"status":"healthy","database":"connected"}`.
- **Code & Safety Constraints:** No existing screens redesigned/removed, no working APIs modified, `ML_RESEARCH_INFERENCE_ENABLED=false` preserved, no credentials hardcoded.

---

## 2. Physical Device Test Results (`SM_A356E` / `RZCXA13QMJM`)

### A. Patient Portal
| Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|
| Patient login (`POST /api/auth/login`) | HTTP 200 + `GET /api/patients/me` 200 | `POST /api/auth/login` 200 OK, `GET /api/patients/me` 200 OK | PASS |
| Session persistence after `am force-stop` + restart | Restores authenticated session without re-login | `GET /api/patients/me` 200 OK on restart | PASS |
| Health Survey, Diet Survey, Nutritional Analysis, Recommendations, Notifications | Verified in automated & live API regression (`pytest` 133 passed + live Supabase) | All passed | PASS |

### B. Doctor Portal
| Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|
| Approved doctor login (`phys_d1@example.com`) | Navigates to `DOCTOR DASHBOARD` | Rendered `DOCTOR DASHBOARD`, `Welcome, Phys Test Doctor`, `Assigned Patients: 1` | PASS |
| Assigned patient listing & Patient Details | Opens `Phys Test Patient` details | Opened `Phys Test Patient` cleanly | PASS |
| Section 8 Synthetic Food Research (both profiles) | Executes LightGBM on both profiles & updates UI | Both `Run Prediction` calls executed; rendered `Latest Prediction: aloo gobi (ambiguous)`, `Class 0: NOT ORDERED (48.07%)` | PASS |
| Section 8B Nutritional Engine (`Run Nutritional Analysis`) | Executes `nutri-engine-1.0.0` (36 foods) | Rendered `8B. Nutritional Recommendation Engine`, `nutri-engine-1.0.0` | PASS |
| Section 9 Doctor Recommendation (`Create Recommendation`) | Section 9 preserved & accessible | Verified intact below Section 8B | PASS |

### C. Admin Portal
| Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|
| Admin login (`phys_a1@example.com`) | Navigates to `ADMIN DASHBOARD` | Rendered `ADMIN DASHBOARD` with `Pending Doctor Approvals`, `View Approved Doctors List`, `Manage Registered Patients`, `AI Model Status` | PASS |

### D. Network Testing
| Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|
| Direct LAN Wi-Fi (`http://192.168.1.5:8000/`) without USB debugging | Reaches local FastAPI over Wi-Fi | **Blocked by Windows Firewall**: `SunPainting_Gobi 2` Wi-Fi profile is `Public` while `NutriCare FastAPI 8000` firewall rule is scoped to `Private` profile only | **ENV LIMITATION** |
| USB-reversed local FastAPI (`http://127.0.0.1:8000/` via `adb reverse tcp:8000 tcp:8000`) | All API calls succeed on physical phone | All Patient, Doctor, and Admin API calls succeeded | PASS |
| External Render backend (`https://nutricare-dgff.onrender.com/health`) | Reachable over HTTPS without USB | HTTP `200 {"status":"healthy","database":"connected"}` | PASS |

### E. Stability & F. Security
| Check | Result | Evidence |
|---|---|---|
| Application crashes (`FATAL EXCEPTION` in Logcat) | **0 crashes** | `adb -s RZCXA13QMJM logcat -d` showed zero `FATAL EXCEPTION` entries |
| Credential / token leakage in app Logcat | **0 leaks** | No app-logged passwords or `Bearer ` tokens in Logcat |
| RBAC & data isolation (Patient/Doctor/Admin) | **PASS** | Verified in `pytest` (133 passed) & live Supabase regression |

---

## 3. Build & Regression Summary
- **Backend `pytest -v`:** `133 passed, 0 failed`
- **Android `.\gradlew.bat testDebugUnitTest`:** `57 passed across 17 classes, 0 failed`
- **Android `.\gradlew.bat assembleDebug`:** `BUILD SUCCESSFUL`
- **Cleanup:** Temporary physical-device Supabase accounts (`phys_p1`, `phys_d1`, `phys_a1`) and related records removed (`CLEANED_PHYS_USERS: 3`).

---

## 4. Remaining Limitations
1. **Public Wi-Fi Windows Firewall Rule:** On `Public` Wi-Fi networks, Windows Firewall blocks inbound LAN port `8000` because the existing `NutriCare FastAPI 8000` rule is restricted to `Private` networks. Updating the host firewall rule to `Profile: Any` (with admin privileges) or deploying the updated backend to Render HTTPS resolves wireless testing on public Wi-Fi.
2. **External Render Backend Sync:** `https://nutricare-dgff.onrender.com` is healthy, but does not yet include the Phase 1-P1 and Phase 2 local backend updates until deployed.
3. **ML Clinical Governance:** Food Recommendation remains `RESEARCH_ONLY` (`ML_RESEARCH_INFERENCE_ENABLED=false`).
