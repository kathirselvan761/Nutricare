    # NutriCare AI – Physical Device UI Testing Report (Phase 2)

    ## 1. Device & Build Information
    - **Device Serial:** `RZCXA13QMJM`
    - **Model:** Samsung `SM_A356E`
    - **Android Version:** Android `17`
    - **Screen Resolution:** `1080x2340`
    - **APK Installed:** `app/build/outputs/apk/debug/app-debug.apk` (`adb install -r` -> `Success`)
    - **Build & Unit Tests:** `.\gradlew.bat assembleDebug testDebugUnitTest` -> `BUILD SUCCESSFUL in 1m 43s` (`45 actionable tasks: 7 executed, 38 up-to-date`)

    ---

    ## 2. Screens Visually Tested on Device (Light & Dark Mode)

    All screens listed below were opened on `RZCXA13QMJM`, captured via `adb shell screencap`, and visually inspected in both **Light Mode** (`cmd uimode night no`) and **Dark Mode** (`cmd uimode night yes`):

    | Screen | Light Mode | Dark Mode | Visual Observations |
    |---|---|---|---|
    | `OnboardingScreen` | PASS | PASS | High-contrast green title, badge, description, footer text, pagination dots, and `Next` / `Skip` controls. |
    | `LoginScreen` | PASS | PASS | Crisp labels, borders, placeholders, entered text (`test@example.com`, `Secret123!`), password visibility toggle icon, primary/outlined buttons, and bottom portal links (`Doctor Portal`, `Register Doctor`, `Admin Portal`). |
    | `ForgotPasswordDialog` | PASS | PASS | Proper dialog surface contrast, dark/light green title, readable body copy, email input field, and `Cancel` / `Send Reset Link` buttons. |
    | `SignupScreen` | PASS | PASS | All 4 fields (`Full Name`, `Email Address`, `Password`, `Confirm Password` with eye icons) and `Sign Up` button readable in both themes. |
    | `DoctorLoginScreen` | PASS | PASS | Top back arrow, `DOCTOR PORTAL` badge, subtitle, `Doctor Email` and `Password` fields, `Login as Doctor` button, and `New doctor? Register here` link all clearly visible. |
    | `DoctorRegistrationScreen` | PASS | PASS | Multi-section form (`1. Personal & Contact Details`, `2. Medical Credentials`, `3. Account Password`), placeholders, required `*` markers, and `Submit Doctor Registration` button readable in both themes; smooth scrolling verified. |
    | `AdminLoginScreen` | PASS | PASS | Top back arrow, `ADMIN PORTAL` badge, restricted access subtitle, `Admin Email` and `Password` fields, and `Login as Admin` button crisp in both themes. |

    ---

    ## 3. Functional Testing Results

    | Interaction | Result | Notes |
    |---|---|---|
    | App launch & initial routing | PASS | Opens cleanly to `OnboardingScreen` when no active session exists. |
    | Onboarding `Skip` & portal navigation | PASS | `Skip` opens `LoginScreen`; `Create Account`, `Forgot Password?`, `Doctor Portal`, `Register Doctor`, and `Admin Portal` navigate to their target screens/dialogs. |
    | Form text input & keyboard handling | PASS | Entered `test@example.com` and `Secret123!` on `LoginScreen`; keyboard sits cleanly below the `Password` field without overlapping active inputs. |
    | Password visibility toggle | PASS | Tapping the eye icon on `LoginScreen` toggles between masked dots and plaintext (`Secret123!`) and updates the eye/eye-off icon. |
    | Form validation error display | PASS | Submitting an empty `DoctorRegistrationScreen` displays a high-contrast error banner (`Please fill in all required fields.`). |
    | Theme / configuration change persistence | PASS (after fix) | Initially reset to `OnboardingScreen` on Dark/Light toggle; fixed via `rememberSaveable` in `AppNavigation.kt` and verified on `LoginScreen`, `DoctorLoginScreen`, `DoctorRegistrationScreen`, and `AdminLoginScreen`. |
    | System Back button on secondary screens | ISSUE FOUND | Pressing hardware/system Back (`KEYCODE_BACK`) on secondary screens exits the app because `AppNavigation.kt` has no `BackHandler` (on-screen top-left `←` arrow works as expected). |

    ---

    ## 4. Issue Tracking & Fixes

    | Screen | Theme | Issue | Severity | Proposed Fix | Status |
    |---|---|---|---|---|---|
    | `AppNavigation` (all screens) | Light / Dark | `currentScreen`, `showForgotPassword`, `selectedDoctorId`, `doctorDetailsReturnScreen`, and `selectedAssignedPatientId` used `remember` instead of `rememberSaveable`, causing Dark/Light theme toggles (Activity recreation) to reset the user back to `ONBOARDING`. | Medium | Replace `remember` with `rememberSaveable` in `app/src/main/java/com/example/nutricare/navigation/AppNavigation.kt`. | Fixed & Retested (PASS) |
    | `AppNavigation` (secondary screens) | Light / Dark | Pressing system Back (`KEYCODE_BACK`) exits the app instead of returning to the previous screen (`LoginScreen` / `DoctorLoginScreen`), because no `BackHandler` is registered. | Medium | Add `BackHandler` in `AppNavigation.kt` to pop back to the parent route for secondary screens. | Open (Deferred) |

    ---

    ## 5. Screens Not Tested on Device

    The following authenticated / portal screens were **not** opened or visually tested on `RZCXA13QMJM` during this session because they require an active authenticated Patient, Doctor, or Admin session against a live FastAPI backend:

    - **Patient Portal (Authenticated):** `PatientProfileSetupScreen`, `DashboardScreen`, `HealthSurveyScreen`, `DietSurveyScreen`, `FoodRecommendationScreen`, `DietaryComplianceScreen`, `HealthTrendScreen`, `NotificationsScreen`, `NotificationSettingsScreen`.
    - **Doctor Portal (Authenticated):** `DoctorDashboardScreen`, `AssignedPatientsScreen`, `PatientDetailsScreen` (including Doctor Health Survey / Dietary Survey views).
    - **Admin Portal (Authenticated):** `AdminDashboardScreen` (Pending/Approved Doctors), `DoctorDetailsScreen`, `AiStatusScreen`.

    ---

    ## 6. Screenshot Artifacts
    Screenshots captured during this session are stored in:
    `C:\Users\anand\.gemini\antigravity\brain\9dbbb3df-93c2-4383-9b06-8f4d5d29b69e\scratch\`
    - `nc_light_1.png`, `nc_dark_1.png` (`OnboardingScreen`)
    - `nc_login_light2.png`, `nc_login_dark.png`, `nc_login_saveable_dark.png`, `nc_login_keyboard_dark.png`, `nc_login_pw_visible_dark.png` (`LoginScreen`)
    - `nc_forgot_light.png`, `nc_forgot_dark.png` (`ForgotPasswordDialog`)
    - `nc_signup_light.png`, `nc_signup_dark.png` (`SignupScreen`)
    - `nc_doc_login_light.png`, `nc_doc_login_dark.png` (`DoctorLoginScreen`)
    - `nc_doc_reg_light.png`, `nc_doc_reg_dark.png`, `nc_doc_reg_scroll_light.png`, `nc_doc_reg_err_light.png` (`DoctorRegistrationScreen`)
    - `nc_admin_login_light.png`, `nc_admin_login_dark.png` (`AdminLoginScreen`)
