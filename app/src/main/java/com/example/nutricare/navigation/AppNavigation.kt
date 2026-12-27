package com.example.nutricare.navigation

import androidx.activity.compose.BackHandler
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.nutricare.OnboardingScreen
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.admin.*
import com.example.nutricare.ui.ai.*
import com.example.nutricare.ui.auth.*
import com.example.nutricare.ui.dashboard.*
import com.example.nutricare.ui.dietsurvey.*
import com.example.nutricare.ui.doctor.*
import com.example.nutricare.ui.healthsurvey.*
import com.example.nutricare.ui.notifications.*

@Composable
fun AppNavigation() {
    val context = LocalContext.current.applicationContext
    val sessionRepository = remember(context) { RetrofitClient.getSessionRepository(context) }
    val authRepository = remember(context) { RetrofitClient.getAuthRepository(context) }
    val adminRepository = remember(context) { RetrofitClient.getAdminRepository(context) }
    val doctorRepository = remember(context) { RetrofitClient.getDoctorRepository(context) }
    val aiRepository = remember(context) { RetrofitClient.getAiRepository(context) }
    val aiPredictionRepository = remember(context) { RetrofitClient.getAiPredictionRepository(context) }
    val notificationRepository = remember(context) { RetrofitClient.getNotificationRepository(context) }
    val dietSurveyRepository = remember(context) { RetrofitClient.getDietSurveyRepository(context) }
    val healthSurveyRepository = remember(context) { RetrofitClient.getHealthSurveyRepository(context) }
    val patientProfileRepository = remember(context) { RetrofitClient.getPatientProfileRepository(context) }

    val authViewModel: AuthViewModel = viewModel()
    val adminAuthViewModel: AdminAuthViewModel = viewModel()
    val adminDoctorViewModel: AdminDoctorViewModel = viewModel()
    val aiStatusViewModel: AiStatusViewModel = viewModel()
    val aiPredictionViewModel: AiPredictionViewModel = viewModel()
    val notificationViewModel: NotificationViewModel = viewModel()
    val doctorRegistrationViewModel: DoctorRegistrationViewModel = viewModel()
    val doctorPortalViewModel: DoctorPortalViewModel = viewModel()
    val dashboardViewModel: DashboardViewModel = viewModel()
    val healthSurveyViewModel: HealthSurveyViewModel = viewModel()
    val dietSurveyViewModel: DietSurveyViewModel = viewModel()

    authViewModel.configureRepositories(authRepository, sessionRepository, patientProfileRepository)
    adminAuthViewModel.configureRepository(adminRepository)
    adminDoctorViewModel.configureRepository(adminRepository)
    aiStatusViewModel.configureRepository(aiRepository)
    aiPredictionViewModel.configureRepository(aiPredictionRepository)
    notificationViewModel.configureRepository(notificationRepository)
    doctorRegistrationViewModel.configureRepository(doctorRepository)
    doctorPortalViewModel.configureRepository(doctorRepository)
    dashboardViewModel.configureRepositories(sessionRepository, patientProfileRepository, authRepository)
    healthSurveyViewModel.configureRepositories(sessionRepository, healthSurveyRepository)
    dietSurveyViewModel.configureRepositories(sessionRepository, dietSurveyRepository)

    var selectedDoctorId by rememberSaveable { mutableStateOf<String?>(null) }
    var doctorDetailsReturnScreen by rememberSaveable { mutableStateOf("ADMIN_VERIFIED") }
    var selectedAdminPatientId by rememberSaveable { mutableStateOf<String?>(null) }
    var selectedAssignedPatientId by rememberSaveable { mutableStateOf<String?>(null) }

    var currentScreen by rememberSaveable {
        mutableStateOf(
            when {
                adminAuthViewModel.hasAdminSession() -> "ADMIN_VERIFIED"
                doctorPortalViewModel.hasDoctorSession() -> "DOCTOR_DASHBOARD"
                authViewModel.hasActiveSession() -> "DASHBOARD"
                else -> "ONBOARDING"
            }
        )
    }
    var showForgotPassword by rememberSaveable { mutableStateOf(false) }

    val handleLogout = {
        authViewModel.logout {
            dashboardViewModel.clearProfile()
            healthSurveyViewModel.resetForm()
            dietSurveyViewModel.resetForm()
            currentScreen = "ONBOARDING"
        }
    }

    val backTarget: String? = when (currentScreen) {
        "SIGNUP", "ADMIN_LOGIN", "DOCTOR_LOGIN" -> "LOGIN"
        "DOCTOR_REGISTER" -> "DOCTOR_LOGIN"
        "PROFILE_SETUP", "HEALTH_SURVEY", "DIET_SURVEY", "PATIENT_RECOMMENDATIONS", "DAILY_TRACKING",
        "AI_CHATBOT", "AI_FOOD_RECOMMENDATION", "AI_DIETARY_COMPLIANCE",
        "AI_HEALTH_TREND", "PROFILE", "NOTIFICATIONS" -> "DASHBOARD"
        "PROFILE_SETTINGS" -> "PROFILE"
        "NOTIFICATION_SETTINGS" -> "NOTIFICATIONS"
        "ADMIN_AI_STATUS", "ADMIN_APPROVED_DOCTORS", "ADMIN_PATIENTS" -> "ADMIN_VERIFIED"
        "ADMIN_DOCTOR_DETAILS" -> doctorDetailsReturnScreen
        "ADMIN_PATIENT_DETAILS" -> "ADMIN_PATIENTS"
        "DOCTOR_PATIENTS" -> "DOCTOR_DASHBOARD"
        "DOCTOR_PATIENT_DETAILS" -> "DOCTOR_PATIENTS"
        "DOCTOR_PATIENT_HEALTH_SURVEY", "DOCTOR_PATIENT_DIET_SURVEY", "DOCTOR_RECOMMENDATION_EDITOR" -> "DOCTOR_PATIENT_DETAILS"
        else -> null
    }
    if (backTarget != null) {
        BackHandler { currentScreen = backTarget }
    }

    when (currentScreen) {
        "ONBOARDING" -> {
            OnboardingScreen(onFinish = { currentScreen = "LOGIN" })
        }
        "LOGIN" -> {
            LoginScreen(
                viewModel = authViewModel,
                onLoginSuccess = {
                    dashboardViewModel.loadUserProfile()
                    currentScreen = "DASHBOARD"
                },
                onNavigateToSignup = { currentScreen = "SIGNUP" },
                onForgotPasswordClick = { showForgotPassword = true },
                onNavigateToAdminLogin = { currentScreen = "ADMIN_LOGIN" },
                onNavigateToDoctorRegister = { currentScreen = "DOCTOR_REGISTER" },
                onNavigateToDoctorLogin = { currentScreen = "DOCTOR_LOGIN" }
            )
            if (showForgotPassword) {
                ForgotPasswordDialog(
                    viewModel = authViewModel,
                    onDismiss = { showForgotPassword = false }
                )
            }
        }
        "SIGNUP" -> {
            SignupScreen(
                viewModel = authViewModel,
                onSignupSuccess = { currentScreen = "PROFILE_SETUP" },
                onNavigateBackToLogin = { currentScreen = "LOGIN" }
            )
        }
        "PROFILE_SETUP" -> {
            PatientProfileSetupScreen(
                viewModel = authViewModel,
                onProfileSetupComplete = {
                    dashboardViewModel.loadUserProfile()
                    currentScreen = "DASHBOARD"
                }
            )
        }
        "DASHBOARD", "HOME" -> {
            DashboardScreen(
                dashboardViewModel = dashboardViewModel,
                onNavigateToHealthSurvey = { currentScreen = "HEALTH_SURVEY" },
                onNavigateToDietSurvey = { currentScreen = "DIET_SURVEY" },
                onNavigateToRecommendations = {
                    dashboardViewModel.clearSelectedRecommendation()
                    currentScreen = "PATIENT_RECOMMENDATIONS"
                },
                onNavigateToDietPlan = { currentScreen = "MY_DIET_PLAN" },
                onNavigateToDailyTracking = { currentScreen = "DAILY_TRACKING" },
                onNavigateToChatbot = { currentScreen = "AI_CHATBOT" },
                onNavigateToNotifications = { currentScreen = "NOTIFICATIONS" },
                onLogout = handleLogout
            )
        }
        "PATIENT_RECOMMENDATIONS" -> {
            PatientRecommendationsScreen(
                dashboardViewModel = dashboardViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "HEALTH_SURVEY" -> {
            HealthSurveyScreen(
                viewModel = healthSurveyViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" },
                onNavigateToHistory = { currentScreen = "HEALTH_SURVEY_HISTORY" },
                onSurveySubmitted = {
                    dashboardViewModel.loadUserProfile()
                    currentScreen = "DASHBOARD"
                }
            )
        }
        "HEALTH_SURVEY_HISTORY" -> {
            HealthSurveyHistoryScreen(
                viewModel = healthSurveyViewModel,
                onNavigateBack = { currentScreen = "HEALTH_SURVEY" }
            )
        }
        "DIET_SURVEY" -> {
            DietSurveyScreen(
                viewModel = dietSurveyViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" },
                onSurveySubmitted = { dashboardViewModel.loadUserProfile() }
            )
        }
        "MY_DIET_PLAN" -> {
            DietPlanPlaceholderScreen(onNavigateBack = { currentScreen = "DASHBOARD" })
        }
        "DAILY_TRACKING" -> {
            DailyTrackingPlaceholderScreen(onNavigateBack = { currentScreen = "DASHBOARD" })
        }
        "AI_CHATBOT" -> {
            AIChatbotPlaceholderScreen(onNavigateBack = { currentScreen = "DASHBOARD" })
        }
        "AI_FOOD_RECOMMENDATION" -> {
            FoodRecommendationScreen(
                viewModel = aiPredictionViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "AI_DIETARY_COMPLIANCE" -> {
            DietaryComplianceScreen(
                viewModel = aiPredictionViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "AI_HEALTH_TREND" -> {
            HealthTrendScreen(
                viewModel = aiPredictionViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "PROFILE" -> {
            ProfileScreen(
                dashboardViewModel = dashboardViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" },
                onOpenProfileSettings = { currentScreen = "PROFILE_SETTINGS" },
                onLogout = handleLogout
            )
        }
        "PROFILE_SETTINGS" -> {
            ProfileSettingsScreen(
                dashboardViewModel = dashboardViewModel,
                onNavigateBack = { currentScreen = "PROFILE" }
            )
        }
        "NOTIFICATIONS" -> {
            NotificationScreen(
                viewModel = notificationViewModel,
                onNavigateToSettings = { currentScreen = "NOTIFICATION_SETTINGS" },
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "NOTIFICATION_SETTINGS" -> {
            NotificationSettingsScreen(
                viewModel = notificationViewModel,
                onNavigateBack = { currentScreen = "NOTIFICATIONS" }
            )
        }
        "ADMIN_LOGIN" -> {
            AdminLoginScreen(
                viewModel = adminAuthViewModel,
                onLoginSuccess = { currentScreen = "ADMIN_VERIFIED" },
                onNavigateBack = { currentScreen = "LOGIN" }
            )
        }
        "ADMIN_VERIFIED" -> {
            AdminDashboardScreen(
                authViewModel = adminAuthViewModel,
                doctorViewModel = adminDoctorViewModel,
                onDoctorClick = { doc ->
                    adminDoctorViewModel.selectDoctor(doc)
                    selectedDoctorId = doc.doctorId
                    doctorDetailsReturnScreen = "ADMIN_VERIFIED"
                    currentScreen = "ADMIN_DOCTOR_DETAILS"
                },
                onNavigateToApproved = { currentScreen = "ADMIN_APPROVED_DOCTORS" },
                onNavigateToPatients = { currentScreen = "ADMIN_PATIENTS" },
                onNavigateToAiStatus = { currentScreen = "ADMIN_AI_STATUS" },
                onLogout = { currentScreen = "LOGIN" }
            )
        }
        "ADMIN_PATIENTS" -> {
            AdminPatientsScreen(
                doctorViewModel = adminDoctorViewModel,
                onPatientClick = { patient ->
                    adminDoctorViewModel.selectPatient(patient)
                    selectedAdminPatientId = patient.patientId
                    currentScreen = "ADMIN_PATIENT_DETAILS"
                },
                onNavigateBack = { currentScreen = "ADMIN_VERIFIED" }
            )
        }
        "ADMIN_PATIENT_DETAILS" -> {
            val pid = selectedAdminPatientId
            if (pid != null) {
                AdminPatientDetailsScreen(
                    patientId = pid,
                    doctorViewModel = adminDoctorViewModel,
                    onNavigateBack = { currentScreen = "ADMIN_PATIENTS" }
                )
            } else {
                currentScreen = "ADMIN_PATIENTS"
            }
        }
        "ADMIN_AI_STATUS" -> {
            AiStatusScreen(
                viewModel = aiStatusViewModel,
                onNavigateBack = { currentScreen = "ADMIN_VERIFIED" }
            )
        }
        "ADMIN_DOCTOR_DETAILS" -> {
            DoctorDetailsScreen(
                viewModel = adminDoctorViewModel,
                doctorId = selectedDoctorId,
                onNavigateBack = { currentScreen = doctorDetailsReturnScreen }
            )
        }
        "ADMIN_APPROVED_DOCTORS" -> {
            ApprovedDoctorsScreen(
                viewModel = adminDoctorViewModel,
                onDoctorClick = { doc ->
                    adminDoctorViewModel.selectDoctor(doc)
                    selectedDoctorId = doc.doctorId
                    doctorDetailsReturnScreen = "ADMIN_APPROVED_DOCTORS"
                    currentScreen = "ADMIN_DOCTOR_DETAILS"
                },
                onNavigateBack = { currentScreen = "ADMIN_VERIFIED" }
            )
        }
        "DOCTOR_REGISTER" -> {
            DoctorRegistrationScreen(
                viewModel = doctorRegistrationViewModel,
                onNavigateBack = { currentScreen = "LOGIN" }
            )
        }
        "DOCTOR_LOGIN" -> {
            DoctorLoginScreen(
                viewModel = doctorPortalViewModel,
                onLoginSuccess = { currentScreen = "DOCTOR_DASHBOARD" },
                onNavigateToRegister = { currentScreen = "DOCTOR_REGISTER" },
                onNavigateBack = { currentScreen = "LOGIN" }
            )
        }
        "DOCTOR_DASHBOARD" -> {
            DoctorDashboardScreen(
                viewModel = doctorPortalViewModel,
                onNavigateToPatients = { currentScreen = "DOCTOR_PATIENTS" },
                onLogout = { currentScreen = "LOGIN" }
            )
        }
        "DOCTOR_PATIENTS" -> {
            MyPatientsScreen(
                viewModel = doctorPortalViewModel,
                onPatientClick = { patient ->
                    selectedAssignedPatientId = patient.patientId
                    currentScreen = "DOCTOR_PATIENT_DETAILS"
                },
                onNavigateBack = { currentScreen = "DOCTOR_DASHBOARD" }
            )
        }
        "DOCTOR_PATIENT_DETAILS" -> {
            DoctorPatientDetailsScreen(
                viewModel = doctorPortalViewModel,
                patientId = selectedAssignedPatientId,
                onViewHealthSurvey = { currentScreen = "DOCTOR_PATIENT_HEALTH_SURVEY" },
                onViewDietSurvey = { currentScreen = "DOCTOR_PATIENT_DIET_SURVEY" },
                onCreateRecommendation = {
                    doctorPortalViewModel.startNewRecommendation()
                    currentScreen = "DOCTOR_RECOMMENDATION_EDITOR"
                },
                onOpenRecommendation = { rec ->
                    doctorPortalViewModel.openRecommendation(rec)
                    currentScreen = "DOCTOR_RECOMMENDATION_EDITOR"
                },
                onAddSuggestionToPlan = { item, analysisId ->
                    doctorPortalViewModel.startRecommendationFromSuggestion(item, analysisId)
                    currentScreen = "DOCTOR_RECOMMENDATION_EDITOR"
                },
                onNavigateBack = { currentScreen = "DOCTOR_PATIENTS" }
            )
        }
        "DOCTOR_RECOMMENDATION_EDITOR" -> {
            DoctorRecommendationEditorScreen(
                viewModel = doctorPortalViewModel,
                patientId = selectedAssignedPatientId,
                onNavigateBack = { currentScreen = "DOCTOR_PATIENT_DETAILS" }
            )
        }
        "DOCTOR_PATIENT_HEALTH_SURVEY" -> {
            DoctorHealthSurveyViewScreen(
                viewModel = doctorPortalViewModel,
                patientId = selectedAssignedPatientId,
                onNavigateBack = { currentScreen = "DOCTOR_PATIENT_DETAILS" }
            )
        }
        "DOCTOR_PATIENT_DIET_SURVEY" -> {
            DoctorDietSurveyViewScreen(
                viewModel = doctorPortalViewModel,
                patientId = selectedAssignedPatientId,
                onNavigateBack = { currentScreen = "DOCTOR_PATIENT_DETAILS" }
            )
        }
    }
}
