# NutriCare AI – Complete Android UI Audit and Improvement Report

**Project:** `C:\Mini_project\Nutricare`  
**Date:** 2026-12-16  
**Scope:** Complete Material 3 Light & Dark Mode audit, centralized theme migration, input/dialog/card contrast fixes, and keyboard/small-screen scrollability improvements across Patient, Doctor, Admin, AI, and Notification portals.

---

## 1. All Inspected Screens & Components

### Patient Portal
- [MainActivity.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/MainActivity.kt) (`NutriCareApp`, `AppLogo`, `OnboardingScreen`)
- [LoginScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/auth/LoginScreen.kt)
- [SignupScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/auth/SignupScreen.kt)
- [ForgotPasswordDialog.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/auth/ForgotPasswordDialog.kt)
- [PatientProfileSetupScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/auth/PatientProfileSetupScreen.kt)
- [HomeScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/home/HomeScreen.kt)
- [DashboardScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/dashboard/DashboardScreen.kt)
- [ProfileScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/dashboard/ProfileScreen.kt)
- [HealthSurveyScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/healthsurvey/HealthSurveyScreen.kt) (`FormSectionHeader`, `FormCard`, `FormLabel`)
- [HealthSurveyHistoryScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/healthsurvey/HealthSurveyHistoryScreen.kt)
- [DietSurveyScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/dietsurvey/DietSurveyScreen.kt)
- [AiPredictionScreens.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/ai/AiPredictionScreens.kt) (`FoodRecommendationScreen`, `DietaryComplianceScreen`, `HealthTrendScreen`)
- [PlaceholderScreens.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/dashboard/PlaceholderScreens.kt)
- [NotificationScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/dashboard/NotificationScreen.kt) & [NotificationSettingsScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/notifications/NotificationSettingsScreen.kt)
- *(Note: A dedicated Android Food Logs UI screen does not yet exist; backend endpoints are ready from Part J.)*

### Doctor Portal
- [DoctorRegistrationScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/doctor/DoctorRegistrationScreen.kt)
- [DoctorLoginScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/doctor/DoctorLoginScreen.kt)
- [DoctorDashboardScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/doctor/DoctorDashboardScreen.kt)
- [MyPatientsScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/doctor/MyPatientsScreen.kt)
- [DoctorPatientDetailsScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/doctor/DoctorPatientDetailsScreen.kt)
- [DoctorHealthSurveyViewScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/doctor/DoctorHealthSurveyViewScreen.kt)
- [DoctorDietSurveyViewScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/doctor/DoctorDietSurveyViewScreen.kt)

### Admin Portal
- [AdminLoginScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/admin/AdminLoginScreen.kt)
- [AdminDashboardScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/admin/AdminDashboardScreen.kt)
- [AdminVerifiedScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/admin/AdminVerifiedScreen.kt)
- [DoctorDetailsScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/admin/DoctorDetailsScreen.kt)
- [ApprovedDoctorsScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/admin/ApprovedDoctorsScreen.kt)
- [AiStatusScreen.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/admin/AiStatusScreen.kt)

---

## 2. UI Problems Identified

1. **Template-Only `Color.kt` & `Theme.kt`:** `NutricareTheme` used Android's default purple/pink template palette and `dynamicColor = true`, bypassing NutriCare's green brand identity.
2. **Global Static Light-Only Constants:** `DarkGreen` (`#1B3B2B`), `LightGreenBg` (`#F7FBF7`), and `BadgeBg` (`#E8F0EA`) in `MainActivity.kt` were non-composable constants used across 28 UI files, preventing Dark Mode adaptation.
3. **Missing Scrollability & Keyboard Padding:** `LoginScreen.kt`, `PatientProfileSetupScreen.kt`, and `OnboardingScreen` lacked `verticalScroll` / `imePadding()`, risking button clipping on smaller screens or when the soft keyboard opened.
4. **Missing Password Visibility Toggles:** `LoginScreen.kt` and `SignupScreen.kt` masked passwords without a show/hide visibility icon.

---

## 3. Dark Mode Problems Identified & Fixed

1. **White Text on White Input Fields:** `OutlinedTextField` in `LoginScreen`, `SignupScreen`, `PatientProfileSetupScreen`, `DoctorLoginScreen`, and `AdminLoginScreen` hardcoded `focusedContainerColor = Color.White` / `unfocusedContainerColor = Color.White` without setting `focusedTextColor` / `unfocusedTextColor`, causing Material 3 Dark Mode `onSurface` (white) text to render on a white background.
2. **Invisible Dark Green Headings & Icons:** `DarkGreen` (`#1B3B2B`) text and icons rendered on dark `AlertDialog` (`ForgotPasswordDialog`, `DoctorDetailsScreen`) and dark surfaces in Dark Mode.
3. **Blinding Light Scaffold/Card Surfaces:** `Scaffold(containerColor = LightGreenBg)` and `CardDefaults.cardColors(containerColor = Color.White)` forced bright backgrounds while system Dark Mode components used light text.
4. **Low-Contrast Secondary Text & Badges:** `Color.Gray` / `Color.DarkGray` and light-only status hexes (`0xFFE8F5E9`, `0xFFFFF3E0`, `0xFFFFF8E1`, `0xFFFFEBEE`) lacked Dark Mode equivalents.

---

## 4. Placeholder & Input Field Corrections

- Created `nutriCareOutlinedTextFieldColors()` in [Theme.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/theme/Theme.kt) binding `focusedTextColor` / `unfocusedTextColor` to `onSurface`, `focusedContainerColor` / `unfocusedContainerColor` to `surface`, `focusedPlaceholderColor` / `unfocusedPlaceholderColor` to `onSurfaceVariant`, `focusedBorderColor` to `primary`, `unfocusedBorderColor` to `outline`, and `cursorColor` to `primary`.
- Added password visibility toggles (`Icons.Default.Visibility` / `VisibilityOff`) and `imePadding()` + `verticalScroll(rememberScrollState())` to `LoginScreen` and `SignupScreen`.

---

## 5. Theme Changes

- **[Color.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/theme/Color.kt):** Defined dedicated Light (`#1B3B2B` primary, `#F7FBF7` background, `#FFFFFF` surface, `#E8F0EA` primaryContainer) and Dark (`#81C784` primary, `#0E1511` background, `#16201B` surface, `#1E3F2B` primaryContainer) palettes plus semantic warning/success/error containers.
- **[Theme.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/theme/Theme.kt):** Configured `LightColorScheme`, `DarkColorScheme`, `dynamicColor = false` default, `LocalNutriCareSemanticColors`, and `nutriCareOutlinedTextFieldColors()`.
- **[MainActivity.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/MainActivity.kt):** Removed static `DarkGreen`, `LightGreenBg`, and `BadgeBg` constants so all screens use `MaterialTheme.colorScheme`.

---

## 6. Files Created and Modified

- **Created:** `md_files/NUTRICARE_UI_AUDIT_AND_IMPROVEMENT_REPORT.md`
- **Modified (Theme & Core):** `Color.kt`, `Theme.kt`, `MainActivity.kt`
- **Modified (Auth & Patient):** `LoginScreen.kt`, `SignupScreen.kt`, `ForgotPasswordDialog.kt`, `PatientProfileSetupScreen.kt`, `HomeScreen.kt`, `DashboardScreen.kt`, `ProfileScreen.kt`, `PlaceholderScreens.kt`, `HealthSurveyScreen.kt`, `HealthSurveyHistoryScreen.kt`, `DietSurveyScreen.kt`, `AiPredictionScreens.kt`, `NotificationScreen.kt`, `NotificationSettingsScreen.kt`
- **Modified (Doctor Portal):** `DoctorDashboardScreen.kt`, `DoctorDietSurveyViewScreen.kt`, `DoctorHealthSurveyViewScreen.kt`, `DoctorLoginScreen.kt`, `DoctorPatientDetailsScreen.kt`, `DoctorRegistrationScreen.kt`, `MyPatientsScreen.kt`
- **Modified (Admin Portal):** `AdminDashboardScreen.kt`, `AdminLoginScreen.kt`, `AdminVerifiedScreen.kt`, `AiStatusScreen.kt`, `ApprovedDoctorsScreen.kt`, `DoctorDetailsScreen.kt`

---

## 7. Build & Unit Test Results

- **Android Build & Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **`BUILD SUCCESSFUL`** (all compilation tasks and unit tests in `testDebugUnitTest` passed).

---

## 8. Physical Device Testing Results & Screens Not Visually Tested

- **Physical Device (`RZCXA13QMJM`):** Device was disconnected/offline (`adb.exe: no devices/emulators found`) when `adb install -r` was attempted after the build.
- **Screens Not Visually Tested on Device:** None of the screens were visually opened and inspected on a physical device or emulator during this run. All screens were verified for Kotlin compilation, theme token usage, and layout/scroll structure via code audit and JVM unit tests.

---

## 9. Remaining UI Issues

1. Perform an on-device Light Mode and Dark Mode visual walkthrough across all Patient, Doctor, and Admin screens once `RZCXA13QMJM` (or an emulator) is reconnected.
2. Address remaining non-blocking Kotlin deprecation warnings (`Icons.Filled.*` → `Icons.AutoMirrored.Filled.*` and `ExposedDropdownMenu` `menuAnchor()` overload).
3. Implement a dedicated Android Food Logs screen when ready to connect to the Part J `/api/patients/me/food-logs` backend APIs.
