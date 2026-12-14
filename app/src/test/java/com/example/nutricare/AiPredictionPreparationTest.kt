package com.example.nutricare

import com.example.nutricare.data.AiPredictionRepository
import com.example.nutricare.data.AiRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.AiApiService
import com.example.nutricare.data.remote.AiPredictionApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.model.AiPredictionDomain
import com.example.nutricare.model.ResearchPredictionRequest
import com.example.nutricare.ui.ai.AiPredictionViewModel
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

private class PredTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class PredTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class AiPredictionPreparationTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var repository: AiPredictionRepository

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()

        sessionManager = SessionManager(
            store = PredTestKeyValueStore(),
            cipher = PredTestTokenCipher()
        )
        sessionManager.saveSession("patient-uuid-123", "patient-token-abc")

        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = server.url("/").toString()
        )
        val aiRepository = AiRepository(retrofit.create(AiApiService::class.java))
        repository = AiPredictionRepository(
            sessionManager = sessionManager,
            aiRepository = aiRepository,
            predictionApiService = retrofit.create(AiPredictionApiService::class.java)
        )
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        server.shutdown()
    }

    @Test
    fun repository_blocksPredictionPost_whenSafetyDisablesInference() = runTest(testDispatcher) {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "overall_status": "available",
                      "safety": {
                        "mode": "RESEARCH_ONLY",
                        "clinical_deployment": "NOT APPROVED",
                        "clinical_use_allowed": false,
                        "patient_predictions_enabled": false,
                        "research_predictions_enabled": false
                      }
                    }
                    """.trimIndent()
                )
        )

        val result = repository.requestResearchPrediction(
            domain = AiPredictionDomain.FOOD_RECOMMENDATION,
            request = ResearchPredictionRequest(syntheticData = true)
        )

        assertTrue(result.isFailure)
        assertEquals(1, server.requestCount)
        assertEquals("/api/ai/status", server.takeRequest().path)
    }

    @Test
    fun viewModel_loadsDisabledSafetyStatus_andDoesNotFabricatePredictions() = runTest(testDispatcher) {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "overall_status": "available",
                      "safety": {
                        "mode": "RESEARCH_ONLY",
                        "clinical_deployment": "NOT APPROVED",
                        "clinical_use_allowed": false,
                        "patient_predictions_enabled": false,
                        "research_predictions_enabled": false
                      }
                    }
                    """.trimIndent()
                )
        )

        val viewModel = AiPredictionViewModel()
        viewModel.configureRepository(repository)
        viewModel.loadSafetyStatus(AiPredictionDomain.HEALTH_TREND)
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.uiState.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertFalse(viewModel.uiState.isLoading)
        assertFalse(viewModel.uiState.isInferenceEnabled)
        assertNull(viewModel.uiState.predictionResponse)
        assertNotNull(viewModel.uiState.infoMessage)

        viewModel.attemptPreviewInference(AiPredictionDomain.HEALTH_TREND)
        assertNull(viewModel.uiState.predictionResponse)
        assertEquals(1, server.requestCount)
    }
}
