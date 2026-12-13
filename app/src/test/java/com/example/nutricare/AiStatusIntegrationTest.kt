package com.example.nutricare

import com.example.nutricare.data.AiRepository
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.AiApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.admin.AiStatusViewModel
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
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class AiTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class AiTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class AiStatusIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var aiRepository: AiRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        val sessionManager = SessionManager(AiTestKeyValueStore(), AiTestTokenCipher())
        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        aiRepository = AiRepository(retrofit.create(AiApiService::class.java))
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun viewModel_fetchesAvailableAiStatus_andParsesAllModelsAndSafety() = runTest(testDispatcher) {
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "ai_server": {
                    "status": "healthy",
                    "project": "NutriCare AI",
                    "total_models": 3,
                    "loaded_models": 3,
                    "failed_models": 0,
                    "clinical_use_allowed": false,
                    "available": true
                  },
                  "models": {
                    "food_recommendation": { "status": "LOADED", "algorithm": "LightGBM", "task": "classification", "feature_count": 28, "clinical_use_allowed": false },
                    "dietary_compliance": { "status": "LOADED", "algorithm": "LightGBM", "task": "regression", "feature_count": 8, "clinical_use_allowed": false },
                    "health_trend": { "status": "LOADED", "algorithm": "XGBoost", "task": "classification", "feature_count": 14, "clinical_use_allowed": false }
                  },
                  "models_metadata": {
                    "available": true,
                    "total_models": 3,
                    "loaded_models": 3,
                    "total_input_features": 50,
                    "clinical_use_allowed": false
                  },
                  "safety": {
                    "mode": "RESEARCH_ONLY",
                    "clinical_deployment": "NOT APPROVED",
                    "clinical_use_allowed": false,
                    "patient_predictions_enabled": false,
                    "message": "This system is a research prototype.",
                    "available": true
                  },
                  "overall_status": "available"
                }
                """.trimIndent()
            )
        )

        val vm = AiStatusViewModel(aiRepository)
        vm.fetchStatus()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertNull(vm.errorMessage)
        assertNotNull(vm.lastCheckedAt)
        assertEquals("available", vm.aiStatus?.overallStatus)
        assertTrue(vm.aiStatus?.aiServer?.available == true)
        assertEquals("LOADED", vm.aiStatus?.models?.get("food_recommendation")?.status)
        assertEquals("LOADED", vm.aiStatus?.models?.get("dietary_compliance")?.status)
        assertEquals("LOADED", vm.aiStatus?.models?.get("health_trend")?.status)
        assertEquals("RESEARCH_ONLY", vm.aiStatus?.safety?.mode)
        assertEquals("NOT APPROVED", vm.aiStatus?.safety?.clinicalDeployment)
        assertFalse(vm.aiStatus?.safety?.patientPredictionsEnabled == true)
        assertEquals("/api/ai/status", mockServer.takeRequest().path)
    }

    @Test
    fun viewModel_handlesUnavailableMlServer_andRefreshRecovery() = runTest(testDispatcher) {
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "ai_server": { "available": false, "status": "unavailable", "error": "Unable to reach ML server" },
                  "models": {},
                  "models_metadata": { "available": false },
                  "safety": { "available": false, "status": "unavailable" },
                  "overall_status": "unavailable"
                }
                """.trimIndent()
            )
        )

        val vm = AiStatusViewModel(aiRepository)
        vm.fetchStatus()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertEquals("unavailable", vm.aiStatus?.overallStatus)
        assertEquals("Unable to reach ML server", vm.errorMessage)

        // Refresh recovers when server comes back online
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "ai_server": { "available": true, "status": "healthy" },
                  "models": { "food_recommendation": { "status": "LOADED" } },
                  "safety": { "available": true, "mode": "RESEARCH_ONLY", "clinical_deployment": "NOT APPROVED", "patient_predictions_enabled": false },
                  "overall_status": "available"
                }
                """.trimIndent()
            )
        )
        vm.refreshStatus()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertNull(vm.errorMessage)
        assertEquals("available", vm.aiStatus?.overallStatus)
    }

    @Test
    fun repository_handlesMalformedJson_httpErrors_andNetworkFailure() = runTest(testDispatcher) {
        mockServer.enqueue(MockResponse().setResponseCode(200).setBody("not-json{{{"))
        val malformedRes = aiRepository.fetchAiStatus()
        assertTrue(malformedRes.isFailure)
        assertTrue(malformedRes.exceptionOrNull()?.message?.contains("Malformed", ignoreCase = true) == true)

        mockServer.enqueue(MockResponse().setResponseCode(500))
        val httpRes = aiRepository.fetchAiStatus()
        assertTrue(httpRes.isFailure)
        assertEquals(500, (httpRes.exceptionOrNull() as ApiException).statusCode)

        mockServer.shutdown()
        val netRes = aiRepository.fetchAiStatus()
        assertTrue(netRes.isFailure)
    }
}
