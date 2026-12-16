package com.example.nutricare.ui.dashboard

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.remote.PatientRecommendationResponse
import com.example.nutricare.model.User
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Locale
import java.util.TimeZone

class DashboardViewModel(
    private var sessionRepository: SessionRepository? = null,
    private var patientProfileRepository: PatientProfileRepository? = null,
    private var authRepository: AuthRepository? = null
) : ViewModel() {

    fun configureRepositories(
        sessionRepository: SessionRepository,
        patientProfileRepository: PatientProfileRepository,
        authRepository: AuthRepository? = null
    ) {
        val firstInit = this.sessionRepository == null || this.patientProfileRepository == null
        if (this.sessionRepository == null) {
            this.sessionRepository = sessionRepository
        }
        if (this.patientProfileRepository == null) {
            this.patientProfileRepository = patientProfileRepository
        }
        if (this.authRepository == null && authRepository != null) {
            this.authRepository = authRepository
        }
        if (firstInit && currentUserProfile == null && !isLoading && sessionRepository.hasValidSession()) {
            loadUserProfile()
        }
    }

    var currentUserProfile by mutableStateOf<User?>(null)
        private set

    var isLoading by mutableStateOf(false)
        private set

    var errorMessage by mutableStateOf<String?>(null)
        private set

    var recommendations by mutableStateOf<List<PatientRecommendationResponse>>(emptyList())
        private set

    var isRecommendationsLoading by mutableStateOf(false)
        private set

    var recommendationsError by mutableStateOf<String?>(null)
        private set

    var selectedRecommendation by mutableStateOf<PatientRecommendationResponse?>(null)
        private set

    var isRecommendationDetailLoading by mutableStateOf(false)
        private set

    var recommendationDetailError by mutableStateOf<String?>(null)
        private set

    fun loadUserProfile() {
        val sessionRepo = sessionRepository ?: return
        val profileRepo = patientProfileRepository ?: return

        if (!sessionRepo.hasValidSession()) {
            currentUserProfile = null
            return
        }

        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val profileResult = profileRepo.getProfile()
            isLoading = false
            if (profileResult.isSuccess) {
                val profile = profileResult.getOrNull()
                if (profile != null) {
                    currentUserProfile = User(
                        uid = profile.id,
                        name = profile.fullName?.ifBlank { "" } ?: "",
                        email = profile.email ?: profile.phoneNumber ?: "NutriCare Patient",
                        role = profile.role,
                        healthSurveyCompleted = profile.healthSurveyCompleted,
                        dietSurveyCompleted = profile.dietSurveyCompleted,
                        createdAt = parseIsoTimestamp(profile.createdAt)
                    )
                }
            } else {
                val ex = profileResult.exceptionOrNull()
                if (ex is ApiException && ex.statusCode == 401) {
                    sessionRepo.clearSession()
                    currentUserProfile = null
                }
                errorMessage = ex?.message ?: "Failed to load user profile"
            }
        }
    }

    fun updateProfile(fullName: String?, phoneNumber: String?, onComplete: () -> Unit = {}) {
        val profileRepo = patientProfileRepository ?: return
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = profileRepo.updateProfile(fullName = fullName, phoneNumber = phoneNumber)
            isLoading = false
            if (result.isSuccess) {
                val profile = result.getOrNull()
                if (profile != null) {
                    currentUserProfile = User(
                        uid = profile.id,
                        name = profile.fullName?.ifBlank { "" } ?: "",
                        email = profile.email ?: profile.phoneNumber ?: "NutriCare Patient",
                        role = profile.role,
                        healthSurveyCompleted = profile.healthSurveyCompleted,
                        dietSurveyCompleted = profile.dietSurveyCompleted,
                        createdAt = parseIsoTimestamp(profile.createdAt)
                    )
                }
                onComplete()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to update profile"
            }
        }
    }

    fun loadRecommendations() {
        val sessionRepo = sessionRepository ?: return
        val profileRepo = patientProfileRepository ?: return
        if (!sessionRepo.hasValidSession()) {
            recommendations = emptyList()
            return
        }

        isRecommendationsLoading = true
        recommendationsError = null

        viewModelScope.launch {
            val result = profileRepo.getMyRecommendations()
            isRecommendationsLoading = false
            if (result.isSuccess) {
                recommendations = result.getOrNull() ?: emptyList()
            } else {
                recommendationsError = result.exceptionOrNull()?.message
                    ?: "Failed to load dietary recommendations."
            }
        }
    }

    fun selectRecommendation(recommendation: PatientRecommendationResponse) {
        selectedRecommendation = recommendation
        recommendationDetailError = null
    }

    fun loadRecommendationDetail(recommendationId: String) {
        val profileRepo = patientProfileRepository ?: return
        isRecommendationDetailLoading = true
        recommendationDetailError = null

        viewModelScope.launch {
            val result = profileRepo.getMyRecommendation(recommendationId)
            isRecommendationDetailLoading = false
            if (result.isSuccess) {
                selectedRecommendation = result.getOrNull()
            } else {
                recommendationDetailError = result.exceptionOrNull()?.message
                    ?: "Failed to load recommendation details."
            }
        }
    }

    fun clearSelectedRecommendation() {
        selectedRecommendation = null
        recommendationDetailError = null
    }

    fun clearProfile() {
        currentUserProfile = null
        errorMessage = null
        recommendations = emptyList()
        recommendationsError = null
        selectedRecommendation = null
        recommendationDetailError = null
    }

    fun logout(onSuccess: () -> Unit) {
        val authRepo = authRepository
        if (authRepo == null) {
            sessionRepository?.clearSession()
            clearProfile()
            onSuccess()
            return
        }

        viewModelScope.launch {
            authRepo.logout()
            clearProfile()
            onSuccess()
        }
    }

    private fun parseIsoTimestamp(iso: String?): Long {
        if (iso.isNullOrBlank()) return System.currentTimeMillis()
        val formats = listOf(
            "yyyy-MM-dd'T'HH:mm:ss.SSSSSSXXX",
            "yyyy-MM-dd'T'HH:mm:ssXXX",
            "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'",
            "yyyy-MM-dd'T'HH:mm:ss'Z'"
        )
        for (pattern in formats) {
            try {
                val sdf = SimpleDateFormat(pattern, Locale.US)
                sdf.timeZone = TimeZone.getTimeZone("UTC")
                val date = sdf.parse(iso)
                if (date != null) return date.time
            } catch (_: Exception) {
            }
        }
        return System.currentTimeMillis()
    }
}
