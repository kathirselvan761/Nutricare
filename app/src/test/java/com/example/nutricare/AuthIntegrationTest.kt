package com.example.nutricare

import com.example.nutricare.data.ApiException
import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.DietSurveyRepository
import com.example.nutricare.data.HealthSurveyRepository
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.DietSurveyApiService
import com.example.nutricare.data.remote.HealthSurveyApiService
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

private class AuthTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class AuthTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class AuthIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var store: AuthTestKeyValueStore
    private lateinit var sessionManager: SessionManager
    private lateinit var patientApi: PatientApiService
    private lateinit var authRepository: AuthRepository
    private lateinit var sessionRepository: SessionRepository
    private lateinit var profileRepository: PatientProfileRepository
    private lateinit var healthSurveyRepository: HealthSurveyRepository
    private lateinit var dietSurveyRepository: DietSurveyRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        store = AuthTestKeyValueStore()
        sessionManager = SessionManager(store, AuthTestTokenCipher())
        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        patientApi = retrofit.create(PatientApiService::class.java)
        authRepository = AuthRepository(sessionManager, patientApi)
        sessionRepository = SessionRepository(sessionManager, patientApi)
        profileRepository = PatientProfileRepository(patientApi)
        healthSurveyRepository = HealthSurveyRepository(retrofit.create(HealthSurveyApiService::class.java))
        dietSurveyRepository = DietSurveyRepository(retrofit.create(DietSurveyApiService::class.java))
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun login_storesToken_omitsAuthHeader_andLoadsExistingProfileAndSurveys() = runTest(testDispatcher) {
        val existingUuid = "550e8400-e29b-41d4-a716-446655440000"
        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "patient_id": "$existingUuid",
                      "access_token": "login_secret_token",
                      "token_type": "bearer",
                      "profile": {
                        "id": "$existingUuid",
                        "full_name": "Arjun Verma",
                        "email": "arjun@example.com",
                        "role": "patient",
                        "is_active": true,
                        "health_survey_completed": true,
                        "diet_survey_completed": true
                      }
                    }
                    """.trimIndent()
                )
        )

        val vm = AuthViewModel(authRepository, sessionRepository, profileRepository)
        vm.loginEmail = "arjun@example.com"
        vm.loginPassword = "Password1234"

        var loginOk = false
        vm.login { loginOk = true }
        repeat(40) {
            advanceUntilIdle()
            if (!vm.loginLoading) return@repeat
            Thread.sleep(25)
        }

        assertTrue(loginOk)
        assertTrue(sessionManager.hasValidSession())
        assertEquals(existingUuid, sessionManager.getPatientId())
        assertEquals("login_secret_token", sessionManager.getAccessToken())

        val loginReq = mockServer.takeRequest()
        assertEquals("POST", loginReq.method)
        assertEquals("/api/auth/login", loginReq.path)
        assertNull(loginReq.getHeader("Authorization"))

        // Simulate app restart reusing same encrypted store (must not create anonymous patient)
        val restartedSessionMgr = SessionManager(store, AuthTestTokenCipher())
        val restartedSessionRepo = SessionRepository(restartedSessionMgr, patientApi)
        assertTrue(restartedSessionRepo.hasValidSession())
        assertEquals(existingUuid, restartedSessionMgr.getPatientId())

        // Load existing profile, health survey, and diet survey using stored patient_id
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"id":"$existingUuid","full_name":"Arjun Verma","email":"arjun@example.com","role":"patient","is_active":true,"health_survey_completed":true,"diet_survey_completed":true}"""
            )
        )
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"id":"11111111-1111-1111-1111-111111111111","patient_id":"$existingUuid","age":35,"gender":"Male","height_cm":176.0,"weight_kg":74.0}"""
            )
        )
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"id":"22222222-2222-2222-2222-222222222222","patient_id":"$existingUuid","food_preference":"Vegetarian","meals_per_day":3}"""
            )
        )

        val dashVm = DashboardViewModel(restartedSessionRepo, profileRepository, authRepository)
        dashVm.loadUserProfile()
        repeat(40) {
            advanceUntilIdle()
            if (!dashVm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals("Arjun Verma", dashVm.currentUserProfile?.name)
        assertEquals("arjun@example.com", dashVm.currentUserProfile?.email)

        val hs = healthSurveyRepository.getHealthSurvey(existingUuid)
        assertTrue(hs.isSuccess)
        assertEquals(35, hs.getOrNull()?.age)

        val ds = dietSurveyRepository.getDietSurvey(existingUuid)
        assertTrue(ds.isSuccess)
        assertEquals("Vegetarian", ds.getOrNull()?.foodPreference)
    }

    @Test
    fun invalidLogin_returns401_andDoesNotStoreSession() = runTest(testDispatcher) {
        mockServer.enqueue(MockResponse().setResponseCode(401).setBody("""{"detail":"Invalid email or password"}"""))

        val res = authRepository.login("wrong@example.com", "badpass")
        assertTrue(res.isFailure)
        assertEquals(401, (res.exceptionOrNull() as ApiException).statusCode)
        assertFalse(sessionManager.hasValidSession())
    }

    @Test
    fun logout_revokesBackendSession_andClearsLocalToken() = runTest(testDispatcher) {
        sessionManager.saveSession("550e8400-e29b-41d4-a716-446655440000", "tok_to_revoke")
        mockServer.enqueue(MockResponse().setResponseCode(200).setBody("""{"message":"Session revoked successfully"}"""))

        val res = authRepository.logout()
        assertTrue(res.isSuccess)
        assertFalse(sessionManager.hasValidSession())

        val req = mockServer.takeRequest()
        assertEquals("POST", req.method)
        assertEquals("/api/patients/session/revoke", req.path)
        assertEquals("Bearer tok_to_revoke", req.getHeader("Authorization"))
    }

    @Test
    fun networkFailure_preservesExistingSessionToken_andDoesNotRetryPost() = runTest(testDispatcher) {
        val existingUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(existingUuid, "valid_existing_token")

        // Simulate unreachable/stopped server
        mockServer.shutdown()

        val dashVm = DashboardViewModel(sessionRepository, profileRepository, authRepository)
        dashVm.loadUserProfile()
        repeat(40) {
            advanceUntilIdle()
            if (!dashVm.isLoading) return@repeat
            Thread.sleep(25)
        }

        // Token must NOT be cleared on transient network failure
        assertTrue(sessionManager.hasValidSession())
        assertEquals("valid_existing_token", sessionManager.getAccessToken())

        // Registration POST fails cleanly without creating local session
        val regRes = authRepository.register("Test User", "test@example.com", "Password123")
        assertTrue(regRes.isFailure)
        assertEquals("valid_existing_token", sessionManager.getAccessToken())
    }
}
