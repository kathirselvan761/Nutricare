# 🥗 NutriCare AI — AI-Based Nutrition Decision Support System

[![Android](https://img.shields.io/badge/Platform-Android-green.svg)](https://developer.android.com)
[![Kotlin](https://img.shields.io/badge/Language-Kotlin-blue.svg)](https://kotlinlang.org)
[![Compose](https://img.shields.io/badge/UI-Jetpack%20Compose-brightgreen.svg)](https://developer.android.com/jetpack/compose)
[![Firebase](https://img.shields.io/badge/Backend-Firebase-FFCA28.svg)](https://firebase.google.com)

**NutriCare AI** is a comprehensive, AI-powered health and nutrition decision support Android application built with Kotlin, Jetpack Compose, Material 3, and Firebase. It empowers patients to manage their dietary requirements, submit detailed health condition surveys, view historical health assessments, and receive personalized nutrition guidance.

---

## 📱 Project Modules & Features

### 1. Onboarding & Authentication Flow
- **Onboarding Carousel**: Multi-page introduction explaining privacy, health tracking, and AI-powered recommendations.
- **Firebase Authentication**:
  - **Sign Up**: Register with Full Name, Email, Password ($\ge$ 8 chars), and Confirm Password.
  - **Login**: Secure Email/Password login with session persistence.
  - **Password Reset**: Send reset links to registered email addresses.
  - **Logout**: Complete sign-out functionality.
- **Patient Profile Setup**: Post-registration onboarding for initial health goals and dietary preferences.

### 2. Patient Dashboard
- **Main Hub**: Highlights active patient health status, survey progress, quick feature shortcuts, and bottom navigation.
- **Quick Shortcuts**:
  - 🩺 **Health Condition Survey**
  - 🥗 **Dietary Preference Survey**
  - 📋 **My AI Diet Plan**
  - 📊 **Daily Food & Water Tracking**
  - 🤖 **AI Nutritionist Chatbot**
- **User Profile Management**: View and update patient profile details.
- **Notifications Screen**: Health reminders and system alerts.

### 3. Health & Medical Survey Module
- **Comprehensive Survey Form**: Collects health data including primary health condition, current symptoms, allergies, medical history, and treatment details.
- **Firestore Storage**: Saves completed surveys to the `health_surveys` Firestore collection under the patient's UID.
- **Survey History**: Enables patients to view their previous health survey submissions chronologically.

---

## 🏗️ Project Architecture & Structure

NutriCare AI follows Google's recommended **MVVM (Model-View-ViewModel)** architecture and **Repository Pattern**:

```
com.example.nutricare
│
├── data/                             # Data Layer (Repositories)
│   ├── AuthRepository.kt              # Firebase Authentication operations
│   ├── UserRepository.kt              # Cloud Firestore user profile CRUD
│   └── HealthSurveyRepository.kt      # Cloud Firestore survey storage & retrieval
│
├── model/                            # Data Models
│   ├── User.kt                        # User entity schema
│   └── HealthSurvey.kt                # Health survey entity schema
│
├── ui/                               # Presentation Layer (Jetpack Compose)
│   ├── auth/                         # Authentication & Sign-Up Components
│   │   ├── AuthViewModel.kt
│   │   ├── LoginScreen.kt
│   │   ├── SignupScreen.kt
│   │   ├── PatientProfileSetupScreen.kt
│   │   └── ForgotPasswordDialog.kt
│   ├── dashboard/                    # Patient Dashboard & Navigation
│   │   ├── DashboardViewModel.kt
│   │   ├── DashboardScreen.kt
│   │   ├── ProfileScreen.kt
│   │   ├── NotificationScreen.kt
│   │   └── PlaceholderScreens.kt     # Diet Survey, Diet Plan, Tracking, Chatbot
│   ├── healthsurvey/                 # Medical & Health Questionnaire Module
│   │   ├── HealthSurveyViewModel.kt
│   │   ├── HealthSurveyScreen.kt
│   │   └── HealthSurveyHistoryScreen.kt
│   └── theme/                        # Design System, Colors & Typography
│
└── navigation/
    └── AppNavigation.kt               # Central Navigation Controller & State Router
```

---

## 🗄️ Database Collections (Cloud Firestore)

### Collection: `users`
Document ID: `{userId}` (Firebase UID)

| Field | Type | Description |
| :--- | :--- | :--- |
| `uid` | String | User's unique Firebase Auth ID |
| `name` | String | Full Name |
| `email` | String | Email Address |
| `role` | String | User Role (Default: `"patient"`) |
| `createdAt` | Long | Timestamp of creation |

### Collection: `health_surveys`
Document ID: Auto-generated per survey submission

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | String | Unique survey ID |
| `userId` | String | Associated Patient UID |
| `primaryCondition` | String | Primary health condition/diagnosis |
| `symptoms` | List\<String\> | Reported symptoms |
| `allergies` | String | Food or drug allergies |
| `timestamp` | Long | Date and time submitted |

---

## 🔐 Firestore Security Rules

```javascript
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /users/{userId} {
      allow read, update: if request.auth != null && request.auth.uid == userId
        && (!request.resource.data.diff(resource.data).affectedKeys().hasAny(['role']) || request.resource.data.role == resource.data.role);
      allow create: if request.auth != null && request.auth.uid == userId
        && request.resource.data.role == 'patient';
    }
    match /health_surveys/{surveyId} {
      allow read, write: if request.auth != null && request.resource.data.userId == request.auth.uid;
      allow read: if request.auth != null && resource.data.userId == request.auth.uid;
    }
  }
}
```

---

## 🚀 Getting Started

### Installation & Build

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/kathirselvan761/Nutricare.git
   cd Nutricare
   ```

2. **Verify `google-services.json`**:
   Ensure `app/google-services.json` contains package name `com.example.nutricare`.

3. **Build & Run**:
   ```bash
   ./gradlew assembleDebug
   ```
   Open in **Android Studio** and click **Run 'app'**.

---

## 📄 License

Developed for **NutriCare AI**. All rights reserved.
