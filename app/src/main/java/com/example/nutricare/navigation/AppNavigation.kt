package com.example.nutricare.navigation

import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.nutricare.OnboardingScreen
import com.example.nutricare.chatbot.ui.ChatHistoryScreen
import com.example.nutricare.chatbot.ui.ChatbotScreen
import com.example.nutricare.chatbot.ui.ChatbotViewModel
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.admin.*
import com.example.nutricare.ui.auth.*
import com.example.nutricare.ui.dashboard.*
import com.example.nutricare.ui.dietsurvey.*
import com.example.nutricare.ui.doctor.*
import com.example.nutricare.ui.healthsurvey.*

@Composable
fun AppNavigation() {
    val context = LocalContext.current.applicationContext
    val sessionRepository = remember(context) { RetrofitClient.getSessionRepository(context) }
    val authRepository = remember(context) { RetrofitClient.getAuthRepository(context) }
    val adminRepository = remember(context) { RetrofitClient.getAdminRepository(context) }
    val doctorRepository = remember(context) { RetrofitClient.getDoctorRepository(context) }
    val dietSurveyRepository = remember(context) { RetrofitClient.getDietSurveyRepository(context) }
    val healthSurveyRepository = remember(context) { RetrofitClient.getHealthSurveyRepository(context) }
    val patientProfileRepository = remember(context) { RetrofitClient.getPatientProfileRepository(context) }
    val chatbotRepository = remember(context) { RetrofitClient.getChatbotRepository(context) }
    val nutritionRepository = remember(context) { RetrofitClient.getNutritionRepository(context) }
    val assignmentRepository = remember(context) { RetrofitClient.getAssignmentRepository(context) }

    val authViewModel: AuthViewModel = viewModel()
    val adminAuthViewModel: AdminAuthViewModel = viewModel()
    val adminDoctorViewModel: AdminDoctorViewModel = viewModel()
    val assignmentViewModel: AssignmentViewModel = viewModel()
    val doctorRegistrationViewModel: DoctorRegistrationViewModel = viewModel()
    val doctorPortalViewModel: DoctorPortalViewModel = viewModel()
    val dashboardViewModel: DashboardViewModel = viewModel()
    val healthSurveyViewModel: HealthSurveyViewModel = viewModel()
    val dietSurveyViewModel: DietSurveyViewModel = viewModel()
    val patientCareViewModel: PatientCareViewModel = viewModel()
    val chatbotViewModel: ChatbotViewModel = viewModel {
        ChatbotViewModel(chatbotRepository)
    }

    authViewModel.configureRepositories(authRepository, sessionRepository, patientProfileRepository)
    adminAuthViewModel.configureRepository(adminRepository)
    adminDoctorViewModel.configureRepository(adminRepository)
    doctorRegistrationViewModel.configureRepository(doctorRepository)
    doctorPortalViewModel.configureRepository(doctorRepository)
    dashboardViewModel.configureRepositories(sessionRepository, patientProfileRepository, authRepository)
    healthSurveyViewModel.configureRepositories(sessionRepository, healthSurveyRepository)
    dietSurveyViewModel.configureRepositories(sessionRepository, dietSurveyRepository)
    patientCareViewModel.configureRepository(nutritionRepository)
    assignmentViewModel.configure(assignmentRepository, adminRepository)

    var selectedDoctorId by remember { mutableStateOf<String?>(null) }
    var doctorDetailsReturnScreen by remember { mutableStateOf("ADMIN_VERIFIED") }
    var aiPredictionsReturnScreen by remember { mutableStateOf("DASHBOARD") }
    var selectedAssignedPatientId by remember { mutableStateOf<String?>(null) }
    var assignPreselectDoctorId by remember { mutableStateOf<String?>(null) }
    var assignPreselectPatientId by remember { mutableStateOf<String?>(null) }
    var manageFilterDoctorId by remember { mutableStateOf<String?>(null) }

    var currentScreen by remember {
        mutableStateOf(
            when {
                adminAuthViewModel.hasAdminSession() -> "ADMIN_VERIFIED"
                doctorPortalViewModel.hasDoctorSession() -> "DOCTOR_DASHBOARD"
                authViewModel.hasActiveSession() -> "DASHBOARD"
                else -> "ONBOARDING"
            }
        )
    }
    var showForgotPassword by remember { mutableStateOf(false) }

    val switchLoginRole: (com.example.nutricare.ui.auth.LoginUserType) -> Unit = { targetType ->
        authViewModel.clearLoginTransientState()
        doctorPortalViewModel.clearLoginTransientState()
        adminAuthViewModel.clearLoginTransientState()
        currentScreen = when (targetType) {
            com.example.nutricare.ui.auth.LoginUserType.PATIENT -> "LOGIN"
            com.example.nutricare.ui.auth.LoginUserType.DOCTOR -> "DOCTOR_LOGIN"
            com.example.nutricare.ui.auth.LoginUserType.ADMIN -> "ADMIN_LOGIN"
        }
    }

    val handleLogout = {
        authViewModel.logout {
            dashboardViewModel.clearProfile()
            healthSurveyViewModel.resetForm()
            dietSurveyViewModel.resetForm()
            patientCareViewModel.clearState()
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
                onSelectUserType = switchLoginRole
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
            val careState by patientCareViewModel.uiState.collectAsState()
            LaunchedEffect(Unit) {
                patientCareViewModel.loadNotificationsAndPreferences()
                patientCareViewModel.refreshDietAndAnalysis()
            }
            val approvedReview = careState.reviews.firstOrNull {
                it.approvalState.equals("APPROVED_FOR_EDUCATIONAL_REVIEW", ignoreCase = true)
            }
            val releasedPlan = careState.mealPlans.firstOrNull { it.patientReleaseAllowed }
            DashboardScreen(
                dashboardViewModel = dashboardViewModel,
                unreadNotificationCount = careState.notifications.count { !it.isRead && !it.isCancelled },
                hasDoctorApprovedFoods = approvedReview != null || releasedPlan != null,
                doctorApprovedNotes = approvedReview?.decision?.clinicalNotes,
                approvedMealPreview = releasedPlan?.items?.take(4)?.map {
                    "${it.mealSlot.replaceFirstChar { ch -> ch.uppercase() }}: ${it.foodName}"
                } ?: emptyList(),
                onNavigateToHealthSurvey = { currentScreen = "HEALTH_SURVEY" },
                onNavigateToDietSurvey = { currentScreen = "DIET_SURVEY" },
                onNavigateToDietPlan = { currentScreen = "MY_DIET_PLAN" },
                onNavigateToDailyTracking = { currentScreen = "DAILY_TRACKING" },
                onNavigateToChatbot = { currentScreen = "AI_CHATBOT" },
                onNavigateToNotifications = { currentScreen = "NOTIFICATIONS" },
                onNavigateToMyDoctor = { currentScreen = "MY_DOCTOR" },
                onNavigateToAIPredictions = {
                    aiPredictionsReturnScreen = "DASHBOARD"
                    currentScreen = "AI_PREDICTIONS"
                },
                onLogout = handleLogout
            )
        }
        "AI_PREDICTIONS" -> {
            AIPredictionScreen(
                viewModel = patientCareViewModel,
                onNavigateBack = { currentScreen = aiPredictionsReturnScreen }
            )
        }
        "MY_DOCTOR" -> {
            MyDoctorScreen(
                viewModel = assignmentViewModel,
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
            DietPlanAndAnalysisScreen(
                viewModel = patientCareViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "DAILY_TRACKING" -> {
            DailyMonitoringScreen(
                viewModel = patientCareViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "AI_CHATBOT" -> {
            LaunchedEffect(Unit) {
                chatbotViewModel.ensureActiveSession()
            }
            ChatbotScreen(
                viewModel = chatbotViewModel,
                onOpenHistory = {
                    chatbotViewModel.loadSessions()
                    currentScreen = "CHATBOT_HISTORY"
                },
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "CHATBOT_HISTORY" -> {
            ChatHistoryScreen(
                viewModel = chatbotViewModel,
                onSelectSession = { sessionId ->
                    chatbotViewModel.openSession(sessionId)
                    currentScreen = "AI_CHATBOT"
                },
                onNavigateBack = { currentScreen = "AI_CHATBOT" }
            )
        }
        "PROFILE" -> {
            ProfileScreen(
                dashboardViewModel = dashboardViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" },
                onLogout = handleLogout
            )
        }
        "NOTIFICATIONS" -> {
            NotificationScreen(
                viewModel = patientCareViewModel,
                onNavigateBack = { currentScreen = "DASHBOARD" }
            )
        }
        "ADMIN_LOGIN" -> {
            AdminLoginScreen(
                viewModel = adminAuthViewModel,
                onLoginSuccess = { currentScreen = "ADMIN_VERIFIED" },
                onNavigateBack = {
                    adminAuthViewModel.clearLoginTransientState()
                    currentScreen = "LOGIN"
                },
                onSelectUserType = switchLoginRole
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
                onNavigateToAssignPatient = {
                    assignPreselectDoctorId = null
                    assignPreselectPatientId = null
                    currentScreen = "ADMIN_ASSIGN_PATIENT"
                },
                onNavigateToManageAssignments = {
                    manageFilterDoctorId = null
                    currentScreen = "ADMIN_MANAGE_ASSIGNMENTS"
                },
                onLogout = { currentScreen = "LOGIN" }
            )
        }
        "ADMIN_PATIENTS" -> {
            PatientManagementScreen(
                viewModel = assignmentViewModel,
                onAssignDoctor = { patId ->
                    assignPreselectDoctorId = null
                    assignPreselectPatientId = patId
                    currentScreen = "ADMIN_ASSIGN_PATIENT"
                },
                onManageAssignment = {
                    manageFilterDoctorId = null
                    currentScreen = "ADMIN_MANAGE_ASSIGNMENTS"
                },
                onNavigateBack = { currentScreen = "ADMIN_VERIFIED" }
            )
        }
        "ADMIN_ASSIGN_PATIENT" -> {
            AssignPatientScreen(
                viewModel = assignmentViewModel,
                preselectedDoctorId = assignPreselectDoctorId,
                preselectedPatientId = assignPreselectPatientId,
                onNavigateBack = { currentScreen = "ADMIN_VERIFIED" }
            )
        }
        "ADMIN_MANAGE_ASSIGNMENTS" -> {
            ManageAssignmentsScreen(
                viewModel = assignmentViewModel,
                filterDoctorId = manageFilterDoctorId,
                onNavigateBack = { currentScreen = "ADMIN_VERIFIED" }
            )
        }
        "ADMIN_DOCTOR_DETAILS" -> {
            DoctorDetailsScreen(
                viewModel = adminDoctorViewModel,
                doctorId = selectedDoctorId,
                onAssignPatient = { docId ->
                    assignPreselectDoctorId = docId
                    assignPreselectPatientId = null
                    currentScreen = "ADMIN_ASSIGN_PATIENT"
                },
                onManageAssignments = { docId ->
                    manageFilterDoctorId = docId
                    currentScreen = "ADMIN_MANAGE_ASSIGNMENTS"
                },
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
                onNavigateBack = {
                    doctorRegistrationViewModel.resetForm()
                    currentScreen = "LOGIN"
                }
            )
        }
        "DOCTOR_LOGIN" -> {
            LaunchedEffect(doctorPortalViewModel.pendingApprovalEmail) {
                if (!doctorPortalViewModel.pendingApprovalEmail.isNullOrBlank()) {
                    currentScreen = "DOCTOR_PENDING_APPROVAL"
                }
            }
            DoctorLoginScreen(
                viewModel = doctorPortalViewModel,
                onLoginSuccess = { currentScreen = "DOCTOR_DASHBOARD" },
                onNavigateToRegister = {
                    doctorPortalViewModel.clearPendingApprovalState()
                    currentScreen = "DOCTOR_REGISTER"
                },
                onNavigateBack = {
                    doctorPortalViewModel.clearLoginTransientState()
                    currentScreen = "LOGIN"
                },
                onSelectUserType = switchLoginRole
            )
        }
        "DOCTOR_PENDING_APPROVAL" -> {
            DoctorApprovalPendingScreen(
                email = doctorPortalViewModel.pendingApprovalEmail,
                onNavigateBack = {
                    doctorPortalViewModel.clearPendingApprovalState()
                    currentScreen = "DOCTOR_LOGIN"
                }
            )
        }
        "DOCTOR_DASHBOARD" -> {
            DoctorDashboardScreen(
                viewModel = doctorPortalViewModel,
                onNavigateToPatients = { currentScreen = "DOCTOR_PATIENTS" },
                onNavigateToReviews = { currentScreen = "DOCTOR_REVIEWS" },
                onNavigateToProfile = { currentScreen = "DOCTOR_PROFILE" },
                onLogout = { currentScreen = "LOGIN" }
            )
        }
        "DOCTOR_REVIEWS" -> {
            DoctorReviewQueueScreen(
                viewModel = doctorPortalViewModel,
                onNavigateBack = { currentScreen = "DOCTOR_DASHBOARD" }
            )
        }
        "DOCTOR_PROFILE" -> {
            DoctorProfileScreen(
                viewModel = doctorPortalViewModel,
                onNavigateBack = { currentScreen = "DOCTOR_DASHBOARD" }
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
                onViewFoodHistory = { currentScreen = "DOCTOR_PATIENT_FOOD_HISTORY" },
                onOpenReviewQueue = { currentScreen = "DOCTOR_REVIEWS" },
                onOpenAiPredictions = {
                    aiPredictionsReturnScreen = "DOCTOR_PATIENT_DETAILS"
                    currentScreen = "AI_PREDICTIONS"
                },
                onNavigateBack = { currentScreen = "DOCTOR_PATIENTS" }
            )
        }
        "DOCTOR_PATIENT_FOOD_HISTORY" -> {
            DoctorPatientFoodHistoryScreen(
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
