package com.example.nutricare

import com.example.nutricare.data.ApiException
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.auth.AuthViewModel
import com.example.nutricare.ui.dashboard.DashboardViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class ProfileTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class ProfileTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class PatientProfileIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var sessionRepository: SessionRepository
    private lateinit var profileRepository: PatientProfileRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        sessionManager = SessionManager(ProfileTestKeyValueStore(), ProfileTestTokenCipher())
        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        val patientApi = retrofit.create(PatientApiService::class.java)
        sessionRepository = SessionRepository(sessionManager, patientApi)
        profileRepository = PatientProfileRepository(patientApi)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun profileRepository_getAndUpdateProfile_worksWithBearerAuth() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "profile_token_123")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "$patientUuid",
                      "full_name": "Priya Nair",
                      "phone_number": "+919876543210",
                      "role": "patient",
                      "is_active": true,
                      "created_at": "2026-12-09T10:00:00+00:00",
                      "health_survey_completed": true,
                      "diet_survey_completed": false
                    }
                    """.trimIndent()
                )
        )

        val getRes = profileRepository.getProfile()
        assertTrue(getRes.isSuccess)
        assertEquals("Priya Nair", getRes.getOrNull()?.fullName)
        assertTrue(getRes.getOrNull()?.healthSurveyCompleted == true)
        assertFalse(getRes.getOrNull()?.dietSurveyCompleted == true)

        val getReq = mockServer.takeRequest()
        assertEquals("GET", getReq.method)
        assertEquals("/api/patients/me", getReq.path)
        assertEquals("Bearer profile_token_123", getReq.getHeader("Authorization"))

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "$patientUuid",
                      "full_name": "Priya K. Nair",
                      "phone_number": "+919876543210",
                      "role": "patient",
                      "is_active": true,
                      "health_survey_completed": true,
                      "diet_survey_completed": true
                    }
                    """.trimIndent()
                )
        )

        val putRes = profileRepository.updateProfile(fullName = "Priya K. Nair")
        assertTrue(putRes.isSuccess)
        assertEquals("Priya K. Nair", putRes.getOrNull()?.fullName)

        val putReq = mockServer.takeRequest()
        assertEquals("PUT", putReq.method)
        assertEquals("/api/patients/me", putReq.path)

        mockServer.enqueue(MockResponse().setResponseCode(401))
        val unauthRes = profileRepository.getProfile()
        assertTrue(unauthRes.isFailure)
        assertEquals(401, (unauthRes.exceptionOrNull() as ApiException).statusCode)
    }

    @Test
    fun dashboardViewModel_loadsProfile_andClearsSessionOnLogout() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "dash_token")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "$patientUuid",
                      "full_name": "Rohan Mehta",
                      "role": "patient",
                      "is_active": true,
                      "health_survey_completed": true,
                      "diet_survey_completed": true
                    }
                    """.trimIndent()
                )
        )

        val vm = DashboardViewModel(sessionRepository, profileRepository)
        vm.loadUserProfile()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertEquals("Rohan Mehta", vm.currentUserProfile?.name)
        assertTrue(vm.currentUserProfile?.healthSurveyCompleted == true)
        assertTrue(vm.currentUserProfile?.dietSurveyCompleted == true)

        var loggedOut = false
        vm.logout { loggedOut = true }
        assertTrue(loggedOut)
        assertNull(vm.currentUserProfile)
        assertFalse(sessionRepository.hasValidSession())
    }

    @Test
    fun authViewModel_registersAndLogsInWithoutFirebase() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "patient_id": "$patientUuid",
                      "access_token": "reg_tok",
                      "token_type": "bearer",
                      "profile": {
                        "id": "$patientUuid",
                        "full_name": "Ananya Rao",
                        "email": "ananya@example.com",
                        "role": "patient",
                        "is_active": true
                      }
                    }
                    """.trimIndent()
                )
        )

        val authRepo = com.example.nutricare.data.AuthRepository(
            sessionManager,
            RetrofitClient.createRetrofit(sessionManager, mockServer.url("/").toString())
                .create(PatientApiService::class.java)
        )
        val vm = AuthViewModel(authRepo, sessionRepository, profileRepository)
        vm.signupFullName = "Ananya Rao"
        vm.signupEmail = "ananya@example.com"
        vm.signupPassword = "Password123!"
        vm.signupConfirmPassword = "Password123!"

        var signupDone = false
        vm.signup { signupDone = true }
        repeat(40) {
            advanceUntilIdle()
            if (!vm.signupLoading) return@repeat
            Thread.sleep(25)
        }

        assertTrue(signupDone)
        assertTrue(vm.hasActiveSession())
        assertEquals("Ananya Rao", vm.sessionDisplayName)

        // Forgot password clearly informs user without Firebase
        vm.forgotEmail = "ananya@example.com"
        var resetDone = false
        vm.sendPasswordReset { resetDone = true }
        assertTrue(resetDone)
        assertTrue(vm.forgotMessage?.contains("backend", ignoreCase = true) == true)
    }
}
