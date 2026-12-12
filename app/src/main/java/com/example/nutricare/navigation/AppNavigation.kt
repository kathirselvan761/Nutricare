package com.example.nutricare.navigation

import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.nutricare.OnboardingScreen
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.admin.*
import com.example.nutricare.ui.auth.*
import com.example.nutricare.ui.dashboard.*
import com.example.nutricare.ui.dietsurvey.*
import com.example.nutricare.ui.healthsurvey.*

@Composable
fun AppNavigation() {
    val context = LocalContext.current.applicationContext
    val sessionRepository = remember(context) { RetrofitClient.getSessionRepository(context) }
    val authRepository = remember(context) { RetrofitClient.getAuthRepository(context) }
    val adminRepository = remember(context) { RetrofitClient.getAdminRepository(context) }
    val dietSurveyRepository = remember(context) { RetrofitClient.getDietSurveyRepository(context) }
    val healthSurveyRepository = remember(context) { RetrofitClient.getHealthSurveyRepository(context) }
    val patientProfileRepository = remember(context) { RetrofitClient.getPatientProfileRepository(context) }

    val authViewModel: AuthViewModel = viewModel()
    val adminAuthViewModel: AdminAuthViewModel = viewModel()
    val dashboardViewModel: DashboardViewModel = viewModel()
    val healthSurveyViewModel: HealthSurveyViewModel = viewModel()
    val dietSurveyViewModel: DietSurveyViewModel = viewModel()

    authViewModel.configureRepositories(authRepository, sessionRepository, patientProfileRepository)
    adminAuthViewModel.configureRepository(adminRepository)
    dashboardViewModel.configureRepositories(sessionRepository, patientProfileRepository, authRepository)
    healthSurveyViewModel.configureRepositories(sessionRepository, healthSurveyRepository)
    dietSurveyViewModel.configureRepositories(sessionRepository, dietSurveyRepository)

    var currentScreen by remember {
        mutableStateOf(
            when {
                adminAuthViewModel.hasAdminSession() -> "ADMIN_VERIFIED"
                authViewModel.hasActiveSession() -> "DASHBOARD"
                else -> "ONBOARDING"
            }
        )
    }
    var showForgotPassword by remember { mutableStateOf(false) }

    val handleLogout = {
        authViewModel.logout {
            dashboardViewModel.clearProfile()
            healthSurveyViewModel.resetForm()
            dietSurveyViewModel.resetForm()
            currentScreen = "ONBOARDING"
        }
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
                onNavigateToAdminLogin = { currentScreen = "ADMIN_LOGIN" }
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
                onNavigateToDietPlan = { currentScreen = "MY_DIET_PLAN" },
                onNavigateToDailyTracking = { currentScreen = "DAILY_TRACKING" },
                onNavigateToChatbot = { currentScreen = "AI_CHATBOT" },
                onNavigateToNotifications = { currentScreen = "NOTIFICATIONS" },
                onLogout = handleLogout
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
        "PROFILE" -> {
            ProfileScreen(
                dashboardViewModel = dashboardViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" },
                onLogout = handleLogout
            )
        }
        "NOTIFICATIONS" -> {
            NotificationScreen(onNavigateBack = { currentScreen = "DASHBOARD" })
        }
        "ADMIN_LOGIN" -> {
            AdminLoginScreen(
                viewModel = adminAuthViewModel,
                onLoginSuccess = { currentScreen = "ADMIN_VERIFIED" },
                onNavigateBack = { currentScreen = "LOGIN" }
            )
        }
        "ADMIN_VERIFIED" -> {
            AdminVerifiedScreen(
                viewModel = adminAuthViewModel,
                onLogout = { currentScreen = "LOGIN" }
            )
        }
    }
}
