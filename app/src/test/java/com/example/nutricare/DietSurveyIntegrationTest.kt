package com.example.nutricare

import com.example.nutricare.data.ApiException
import com.example.nutricare.data.DietSurveyRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.DietSurveyApiService
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.model.DietSurveyCreateRequest
import com.example.nutricare.model.DietSurveyUpdateRequest
import com.example.nutricare.model.MealData
import com.example.nutricare.ui.dietsurvey.DietSurveyViewModel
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
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class InMemoryKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class TestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class DietSurveyIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var store: InMemoryKeyValueStore
    private lateinit var sessionManager: SessionManager
    private lateinit var patientApi: PatientApiService
    private lateinit var dietSurveyApi: DietSurveyApiService
    private lateinit var sessionRepository: SessionRepository
    private lateinit var dietSurveyRepository: DietSurveyRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        store = InMemoryKeyValueStore()
        sessionManager = SessionManager(store, TestTokenCipher())

        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        patientApi = retrofit.create(PatientApiService::class.java)
        dietSurveyApi = retrofit.create(DietSurveyApiService::class.java)
        sessionRepository = SessionRepository(sessionManager, patientApi)
        dietSurveyRepository = DietSurveyRepository(dietSurveyApi)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun anonymousSessionCreation_storesEncryptedToken_andOmitsAuthHeader() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        val rawToken = "secure_random_token_123"
        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"patient_id":"$patientUuid","access_token":"$rawToken","token_type":"bearer"}""")
        )

        val result = sessionRepository.ensureSessionInitialized()
        assertTrue(result.isSuccess)
        assertEquals(patientUuid, result.getOrNull())
        assertTrue(sessionManager.hasValidSession())
        assertEquals(rawToken, sessionManager.getAccessToken())

        // Verify stored token is encrypted in underlying store
        val storedValue = store.data["encrypted_access_token"]
        assertNotEquals(rawToken, storedValue)

        val recorded = mockServer.takeRequest()
        assertEquals("POST", recorded.method)
        assertEquals("/api/patients/anonymous", recorded.path)
        assertNull(recorded.getHeader("Authorization"))
    }

    @Test
    fun sessionPersistence_reusesStoredSessionAcrossRestarts() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "persisted_token")

        // Simulate app restart with a new SessionManager & SessionRepository over the same store
        val restartedManager = SessionManager(store, TestTokenCipher())
        val restartedRepo = SessionRepository(restartedManager, patientApi)

        val result = restartedRepo.ensureSessionInitialized()
        assertTrue(result.isSuccess)
        assertEquals(patientUuid, result.getOrNull())
        assertEquals(0, mockServer.requestCount)
    }

    @Test
    fun dietSurveyPost_attachesBearerToken_andOmitsPatientIdInBody() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "my_bearer_token")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
                      "patient_id": "$patientUuid",
                      "food_preference": "Vegetarian",
                      "allergies": ["Peanuts"],
                      "dietary_restrictions": ["Gluten-free"],
                      "meals_per_day": 3,
                      "water_intake_ml": 2500,
                      "breakfast": {"foods": ["Oatmeal", "Berries"]}
                    }
                    """.trimIndent()
                )
        )

        val res = dietSurveyRepository.createDietSurvey(
            DietSurveyCreateRequest(
                foodPreference = "Vegetarian",
                allergies = listOf("Peanuts"),
                dietaryRestrictions = listOf("Gluten-free"),
                mealsPerDay = 3,
                waterIntakeMl = 2500,
                breakfast = MealData(listOf("Oatmeal", "Berries"))
            )
        )

        assertTrue(res.isSuccess)
        assertEquals("Vegetarian", res.getOrNull()?.foodPreference)

        val recorded = mockServer.takeRequest()
        assertEquals("POST", recorded.method)
        assertEquals("/api/diet-surveys/", recorded.path)
        assertEquals("Bearer my_bearer_token", recorded.getHeader("Authorization"))
        val bodyText = recorded.body.readUtf8()
        assertFalse(bodyText.contains("patient_id"))
        assertTrue(bodyText.contains("food_preference"))
    }

    @Test
    fun dietSurveyGet_handlesSuccessAnd404MissingRecord() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "my_bearer_token")

        mockServer.enqueue(MockResponse().setResponseCode(404).setBody("""{"detail":"Dietary survey not found"}"""))
        val missingRes = dietSurveyRepository.getDietSurvey(patientUuid)
        assertTrue(missingRes.isSuccess)
        assertNull(missingRes.getOrNull())

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"id":"11111111-1111-1111-1111-111111111111","patient_id":"$patientUuid","food_preference":"Vegan"}""")
        )
        val foundRes = dietSurveyRepository.getDietSurvey(patientUuid)
        assertTrue(foundRes.isSuccess)
        assertEquals("Vegan", foundRes.getOrNull()?.foodPreference)
    }

    @Test
    fun dietSurveyPut_supportsPartialUpdate_andHandlesErrors() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "my_bearer_token")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"id":"11111111-1111-1111-1111-111111111111","patient_id":"$patientUuid","water_intake_ml":3200}""")
        )

        val putRes = dietSurveyRepository.updateDietSurvey(
            patientUuid,
            DietSurveyUpdateRequest(waterIntakeMl = 3200)
        )
        assertTrue(putRes.isSuccess)
        assertEquals(3200, putRes.getOrNull()?.waterIntakeMl)

        val recorded = mockServer.takeRequest()
        assertEquals("PUT", recorded.method)
        assertEquals("/api/diet-surveys/$patientUuid", recorded.path)
        assertEquals("Bearer my_bearer_token", recorded.getHeader("Authorization"))

        // Verify 401 handling
        mockServer.enqueue(MockResponse().setResponseCode(401))
        val unauthRes = dietSurveyRepository.getDietSurvey(patientUuid)
        assertTrue(unauthRes.isFailure)
        assertEquals(401, (unauthRes.exceptionOrNull() as ApiException).statusCode)

        // Verify network failure handling
        mockServer.shutdown()
        val netRes = dietSurveyRepository.getDietSurvey(patientUuid)
        assertTrue(netRes.isFailure)
    }

    @Test
    fun viewModel_loadsExistingSurvey_andUpdatesViaPut() = runTest(testDispatcher) {
        val patientUuid = "550e8400-e29b-41d4-a716-446655440000"
        sessionManager.saveSession(patientUuid, "vm_token")

        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "22222222-2222-2222-2222-222222222222",
                      "patient_id": "$patientUuid",
                      "food_preference": "Vegetarian",
                      "allergies": ["Soy"],
                      "dietary_restrictions": ["Low-sodium"],
                      "meals_per_day": 3,
                      "water_intake_ml": 2000
                    }
                    """.trimIndent()
                )
        )

        val vm = DietSurveyViewModel(sessionRepository, dietSurveyRepository)
        vm.loadExistingSurvey()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoadingSurvey) return@repeat
            Thread.sleep(25)
        }

        assertTrue(vm.hasExistingSurvey)
        assertEquals("Vegetarian", vm.foodPreference)
        assertEquals("3", vm.mealsPerDayInput)
        assertEquals("2000", vm.waterIntakeMlInput)

        // Update water intake and submit -> should call PUT and set server success message
        vm.waterIntakeMlInput = "3000"
        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "22222222-2222-2222-2222-222222222222",
                      "patient_id": "$patientUuid",
                      "food_preference": "Vegetarian",
                      "allergies": ["Soy"],
                      "dietary_restrictions": ["Low-sodium"],
                      "meals_per_day": 3,
                      "water_intake_ml": 3000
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

        assertEquals("Dietary survey updated on server!", vm.submitSuccessMessage)
        assertNull(vm.submitErrorMessage)
    }
}
