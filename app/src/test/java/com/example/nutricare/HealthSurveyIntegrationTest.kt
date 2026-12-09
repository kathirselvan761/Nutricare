package com.example.nutricare

import com.example.nutricare.data.ApiException
import com.example.nutricare.data.HealthSurveyRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.HealthSurveyApiService
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.model.HealthSurveyCreateRequest
import com.example.nutricare.model.HealthSurveyUpdateRequest
import com.example.nutricare.ui.healthsurvey.HealthSurveyViewModel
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

private class HealthTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class HealthTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class HealthSurveyIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var sessionRepository: SessionRepository
    private lateinit var healthSurveyRepository: HealthSurveyRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        sessionManager = SessionManager(HealthTestKeyValueStore(), HealthTestTokenCipher())
        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        sessionRepository = SessionRepository(
            sessionManager,
            retrofit.create(PatientApiService::class.java)
        )
        healthSurveyRepository = HealthSurveyRepository(
            retrofit.create(HealthSurveyApiService::class.java)
        )
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun healthSurveyPost_attachesBearerToken_andOmitsPatientId() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "health_token_123")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
                      "patient_id": "$patientUuid",
                      "age": 42,
                      "gender": "Female",
                      "height_cm": 165.0,
                      "weight_kg": 68.0,
                      "diagnosed_conditions": ["Diabetes"],
                      "medications": ["Metformin 500mg"],
                      "activity_level": "Moderately Active",
                      "smoking_status": "Non-smoker"
                    }
                    """.trimIndent()
                )
        )

        val res = healthSurveyRepository.createHealthSurvey(
            HealthSurveyCreateRequest(
                age = 42,
                gender = "Female",
                heightCm = 165.0,
                weightKg = 68.0,
                diagnosedConditions = listOf("Diabetes"),
                medications = listOf("Metformin 500mg"),
                activityLevel = "Moderately Active",
                smokingStatus = "Non-smoker"
            )
        )

        assertTrue(res.isSuccess)
        assertEquals(42, res.getOrNull()?.age)
        assertEquals(listOf("Metformin 500mg"), res.getOrNull()?.medications)

        val recorded = mockServer.takeRequest()
        assertEquals("POST", recorded.method)
        assertEquals("/api/health-surveys/", recorded.path)
        assertEquals("Bearer health_token_123", recorded.getHeader("Authorization"))
        val bodyText = recorded.body.readUtf8()
        assertFalse(bodyText.contains("patient_id"))
        assertTrue(bodyText.contains("height_cm"))
    }

    @Test
    fun healthSurveyGet_handlesSuccess404And401() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "health_token_123")

        mockServer.enqueue(MockResponse().setResponseCode(404))
        val missingRes = healthSurveyRepository.getHealthSurvey(patientUuid)
        assertTrue(missingRes.isSuccess)
        assertNull(missingRes.getOrNull())

        mockServer.enqueue(MockResponse().setResponseCode(401))
        val unauthRes = healthSurveyRepository.getHealthSurvey(patientUuid)
        assertTrue(unauthRes.isFailure)
        assertEquals(401, (unauthRes.exceptionOrNull() as ApiException).statusCode)
    }

    @Test
    fun healthSurveyPut_updatesSurvey_andHandlesNetworkError() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "health_token_123")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"id":"aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa","patient_id":"$patientUuid","weight_kg":64.5}""")
        )

        val putRes = healthSurveyRepository.updateHealthSurvey(
            patientUuid,
            HealthSurveyUpdateRequest(weightKg = 64.5)
        )
        assertTrue(putRes.isSuccess)
        assertEquals(64.5, putRes.getOrNull()?.weightKg)

        val recorded = mockServer.takeRequest()
        assertEquals("PUT", recorded.method)
        assertEquals("/api/health-surveys/$patientUuid", recorded.path)

        mockServer.shutdown()
        val netRes = healthSurveyRepository.getHealthSurvey(patientUuid)
        assertTrue(netRes.isFailure)
    }

    @Test
    fun viewModel_loadsExistingSurvey_andSubmitsUpdateViaPut() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "health_vm_token")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                      "patient_id": "$patientUuid",
                      "age": 42,
                      "gender": "Female",
                      "height_cm": 165.0,
                      "weight_kg": 68.0,
                      "diagnosed_conditions": ["Diabetes"],
                      "disease_duration": "1-5 years",
                      "medications": ["Metformin 500mg", "Vitamin D"],
                      "family_history": "Mother had Hypertension",
                      "activity_level": "Moderately Active",
                      "smoking_status": "Non-smoker"
                    }
                    """.trimIndent()
                )
        )

        val vm = HealthSurveyViewModel(sessionRepository, healthSurveyRepository)
        vm.loadExistingSurvey()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoadingSurvey) return@repeat
            Thread.sleep(25)
        }

        assertTrue(vm.hasExistingSurvey)
        assertEquals("42", vm.ageInput)
        assertEquals("Female", vm.genderInput)
        assertEquals("Metformin 500mg, Vitamin D", vm.medicationsInput)
        assertEquals(setOf("Diabetes"), vm.selectedDiseases)

        vm.weightInput = "65.0"
        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                      "patient_id": "$patientUuid",
                      "age": 42,
                      "gender": "Female",
                      "height_cm": 165.0,
                      "weight_kg": 65.0,
                      "diagnosed_conditions": ["Diabetes"],
                      "disease_duration": "1-5 years",
                      "medications": ["Metformin 500mg", "Vitamin D"],
                      "family_history": "Mother had Hypertension",
                      "activity_level": "Moderately Active",
                      "smoking_status": "Non-smoker"
                    }
                    """.trimIndent()
                )
        )

        vm.submitSurvey()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isSubmitting) return@repeat
            Thread.sleep(25)
        }

        assertEquals("Health survey updated on server!", vm.submitSuccessMessage)
        assertNull(vm.submitErrorMessage)
        val putReq = mockServer.takeRequest()
        val secondReq = mockServer.takeRequest()
        assertEquals("GET", putReq.method)
        assertEquals("PUT", secondReq.method)
    }
}
