# Screenshot Index — NutriCare AI

| Filename | Module | Screen Name | Relative Path | Status | Description |
|---|---|---|---|---|---|
| `02_Welcome_Screen.png` | `01_Authentication` | Welcome / Onboarding Screen | `photo/01_Authentication/02_Welcome_Screen.png` | PASS | Introduces NutriCare AI personalized nutrition decision support and privacy notice. |
| `03_Login_Screen.png` | `01_Authentication` | Patient Login Screen | `photo/01_Authentication/03_Login_Screen.png` | PASS | Main login screen with Patient, Create Account, Doctor Portal, Register Doctor, and Admin Portal links. |
| `04_Patient_Signup.png` | `01_Authentication` | Patient Signup Screen | `photo/01_Authentication/04_Patient_Signup.png` | PASS | New patient account registration form with validation. |
| `05_Doctor_Signup.png` | `01_Authentication` | Doctor Signup Screen | `photo/01_Authentication/05_Doctor_Signup.png` | PASS | Doctor onboarding form capturing qualifications, specialization, and license number. |
| `07_Patient_Dashboard.png` | `02_Patient` | Patient Dashboard (Top) | `photo/02_Patient/07_Patient_Dashboard.png` | PASS | Authenticated patient dashboard with survey statuses and bottom-right Chatbot FAB. |
| `07b_Patient_Dashboard_Modules.png` | `02_Patient` | Patient Dashboard (Modules) | `photo/02_Patient/07b_Patient_Dashboard_Modules.png` | PASS | Lower dashboard cards: My Diet Plan, Daily Tracking, AI Predictions, and My Doctor. |
| `08_Patient_My_Doctor.png` | `02_Patient` | Assigned Doctor Screen | `photo/02_Patient/08_Patient_My_Doctor.png` | PASS | Shows the patient's assigned physician (Dr. Meera Sundaram) and approval badge. |
| `09_Health_Survey.png` | `03_Health_Survey` | Health Survey Screen | `photo/03_Health_Survey/09_Health_Survey.png` | PASS | Age, height, weight, BMI, diagnosed conditions, medications, and lifestyle profile. |
| `11_Dietary_Preferences.png` | `03_Health_Survey` | Dietary Preferences & Habits | `photo/03_Health_Survey/11_Dietary_Preferences.png` | PASS | Vegetarian preference, peanut allergy, low-sodium restriction, and South Indian meals. |
| `14a_Doctor_Login.png` | `04_Doctor` | Doctor Portal Login | `photo/04_Doctor/14a_Doctor_Login.png` | PASS | Role-separated clinician login screen. |
| `15_Doctor_Approval_Pending.png` | `04_Doctor` | Doctor Approval Pending Gate | `photo/04_Doctor/15_Doctor_Approval_Pending.png` | PASS | Security gate blocking unverified doctors until approved by an admin. |
| `14_Doctor_Dashboard.png` | `04_Doctor` | Approved Doctor Dashboard | `photo/04_Doctor/14_Doctor_Dashboard.png` | PASS | Clinician workspace with My Patients, Review Queue, and Doctor Profile. |
| `19_Assigned_Patients.png` | `04_Doctor` | Assigned Patients List | `photo/04_Doctor/19_Assigned_Patients.png` | PASS | RBAC-isolated list of patients assigned to Dr. Meera Sundaram. |
| `20_Patient_Health_Details.png` | `04_Doctor` | Patient Health Details | `photo/04_Doctor/20_Patient_Health_Details.png` | PASS | Clinician view of patient surveys, food analysis history, and research-gated AI insights. |
| `20b_Doctor_Review_Queue.png` | `04_Doctor` | Clinician Review Queue | `photo/04_Doctor/20b_Doctor_Review_Queue.png` | PASS | Pending nutrition analyses with safety checklist and Approve/Modify/Reject controls. |
| `20c_Doctor_Review_History.png` | `04_Doctor` | Doctor Review History | `photo/04_Doctor/20c_Doctor_Review_History.png` | PASS | Recorded approve, modification requested, and reject decisions. |
| `16a_Admin_Login.png` | `05_Admin` | Admin Portal Login | `photo/05_Admin/16a_Admin_Login.png` | PASS | Role-isolated administrator sign-in screen. |
| `16_Admin_Approval.png` | `05_Admin` | Admin Dashboard & Approvals | `photo/05_Admin/16_Admin_Approval.png` | PASS | Active patient/doctor metrics, search, Assign button, and pending doctor approvals. |
| `17_Doctor_List_Details.png` | `05_Admin` | Doctor Verification Details | `photo/05_Admin/17_Doctor_List_Details.png` | PASS | Credential inspection view with Approve and Reject controls. |
| `21a_ML_Models_Status.png` | `06_ML_Predictions` | ML Service Status (3/3, 50 Features) | `photo/06_ML_Predictions/21a_ML_Models_Status.png` | PASS | Shows all 3 trained models loaded with research-only safety notice. |
| `21_Food_Recommendation_and_22_Compliance.png` | `06_ML_Predictions` | Food Preference & Compliance Outputs | `photo/06_ML_Predictions/21_Food_Recommendation_and_22_Compliance.png` | PASS | Live LightGBM outputs: Food Preference (0.0) and Dietary Compliance (0.7204). |
| `23_Health_Trend_Prediction.png` | `06_ML_Predictions` | Health Trend Prediction & Warning | `photo/06_ML_Predictions/23_Health_Trend_Prediction.png` | PASS | Live XGBoost output (2.0) with explicit target-leakage audit warning. |
| `25_Daily_Meal_Plan.png` | `07_Diet_Recommendations` | Food Logs & Meal Plan | `photo/07_Diet_Recommendations/25_Daily_Meal_Plan.png` | PASS | Logged Indian/Tamil Nadu foods and meal analysis controls. |
| `30_Nutrition_Details.png` | `07_Diet_Recommendations` | Complete Nutrition Analysis | `photo/07_Diet_Recommendations/30_Nutrition_Details.png` | PASS | Nutrient calculation and educational safety banner (clinical_use_allowed=false). |
| `25b_Meal_Plan_Reviews.png` | `07_Diet_Recommendations` | Educational Plan & Doctor Reviews | `photo/07_Diet_Recommendations/25b_Meal_Plan_Reviews.png` | PASS | Linked doctor review decisions alongside educational meal plan guidance. |
| `24_ML_Prediction_Explanation.png` | `07_Diet_Recommendations` | ML Research Panel (Nutrition) | `photo/07_Diet_Recommendations/24_ML_Prediction_Explanation.png` | PASS | Embedded ML research availability panel inside the nutrition screen. |
| `30b_Daily_Progress_Tracking.png` | `07_Diet_Recommendations` | Daily Progress Tracking | `photo/07_Diet_Recommendations/30b_Daily_Progress_Tracking.png` | PASS | Daily hydration (2,300 ml) and activity (40 min) monitoring log. |
| `31_AI_Chatbot.png` | `08_AI_Chatbot` | AI Chatbot Home | `photo/08_AI_Chatbot/31_AI_Chatbot.png` | PASS | NutriCare AI Assistant with Auto, English, Tamil, and Tanglish mode chips. |
| `32_Chatbot_Conversation_History.png` | `08_AI_Chatbot` | Chatbot Conversation History | `photo/08_AI_Chatbot/32_Chatbot_Conversation_History.png` | PASS | Persisted multilingual sessions stored in PostgreSQL. |
| `33_Chatbot_Tamil_Response.png` | `08_AI_Chatbot` | Tamil & Tanglish AI Responses | `photo/08_AI_Chatbot/33_Chatbot_Tamil_Response.png` | PASS | Live Tamil and Tanglish educational responses on diabetes and hypertension. |
| `34_Notification_Reminders.png` | `09_Notifications` | Notification Reminders Feed | `photo/09_Notifications/34_Notification_Reminders.png` | PASS | Hydration alerts, meal reminders, and clinician review updates. |
| `35_Notification_Preferences.png` | `09_Notifications` | Notification Preferences | `photo/09_Notifications/35_Notification_Preferences.png` | PASS | User-configurable reminder category toggles and privacy controls. |
| `40_Final_Dashboard.png` | `12_Final_Application` | Final Patient Dashboard | `photo/12_Final_Application/40_Final_Dashboard.png` | PASS | Final verified dashboard running on Nothing Phone (3a) Lite. |
| `39_Invalid_Login_Error.png` | `11_Error_Handling` | Invalid Credentials Error Handling | `photo/11_Error_Handling/39_Invalid_Login_Error.png` | PASS | Clean inline error message ('Invalid email or password.') on failed login. |

## Screens Not Separately Captured / Not Implemented
- `01_Splash_Screen.png`: App launches directly into Onboarding / Login (no separate static splash screen).
- `06_Forgot_Password.png`: Dialog present (`ForgotPasswordDialog.kt`); not captured separately in this pass.
- `18_Patient_Doctor_Assignment.png`: Admin Dashboard has active `Assign` button; active assignments verified in `08_Patient_My_Doctor.png`, `19_Assigned_Patients.png`, and `16_Admin_Approval.png`.
- `26-29` (separate Breakfast/Lunch/Evening Snacks/Dinner screens): Implemented as unified meal slots inside Food Logging & Diet Survey rather than separate full-screen routes.
- `36_Edit_Profile.png`, `37_Settings.png`: Profile setup and inline notification preferences exist; no standalone Settings route.
- `13_Before_Fix/` and `14_After_Fix/`: No visual UI defects required modification in this pass.