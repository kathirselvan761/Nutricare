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

    @Test
    fun repository_parsesMockedFoodOrderingResponse_whenSafetyMockEnabled() = runTest(testDispatcher) {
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
                        "research_predictions_enabled": true
                      }
                    }
                    """.trimIndent()
                )
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "patient_id": "patient-uuid-123",
                      "model_name": "food_recommendation",
                      "research_only": true,
                      "prediction_status": "success",
                      "execution_time": 0.12,
                      "prediction_result": {
                        "status": "SUCCESS",
                        "model": "food_recommendation",
                        "prediction": 1,
                        "class_probabilities": {"0": 0.19, "1": 0.81},
                        "interpretation": "Synthetic food ordering prediction. Not nutritional suitability."
                      },
                      "parsed_food_result": {
                        "prediction": 1,
                        "predicted_label": "ordered",
                        "order_probability": 0.81,
                        "class_probabilities": {"0": 0.19, "1": 0.81},
                        "interpretation": "Synthetic food ordering prediction. Not nutritional suitability.",
                        "clinical_use_allowed": false,
                        "patient_consumption_allowed": false
                      },
                      "safety_notice": "RESEARCH_ONLY: Not approved for clinical use."
                    }
                    """.trimIndent()
                )
        )

        val result = repository.requestResearchPrediction(
            domain = AiPredictionDomain.FOOD_RECOMMENDATION,
            request = ResearchPredictionRequest(syntheticData = true)
        )

        assertTrue(result.isSuccess)
        val body = result.getOrNull()
        assertNotNull(body)
        assertEquals("food_recommendation", body?.modelName)
        assertEquals(1, body?.parsedFoodResult?.prediction)
        assertEquals("ordered", body?.parsedFoodResult?.predictedLabel)
        assertEquals(0.81, body?.parsedFoodResult?.orderProbability ?: 0.0, 0.0001)
        assertFalse(body?.parsedFoodResult?.clinicalUseAllowed ?: true)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun viewModel_previewMockFoodResult_handlesClass0And1_withoutNetwork() = runTest(testDispatcher) {
        val viewModel = AiPredictionViewModel()
        viewModel.configureRepository(repository)

        viewModel.previewMockFoodResult(1)
        assertTrue(viewModel.uiState.isMockResult)
        assertEquals(1, viewModel.uiState.predictionResponse?.parsedFoodResult?.prediction)
        assertEquals("ordered", viewModel.uiState.predictionResponse?.parsedFoodResult?.predictedLabel)

        viewModel.previewMockFoodResult(0)
        assertTrue(viewModel.uiState.isMockResult)
        assertEquals(0, viewModel.uiState.predictionResponse?.parsedFoodResult?.prediction)
        assertEquals("not_ordered", viewModel.uiState.predictionResponse?.parsedFoodResult?.predictedLabel)
        assertEquals(0, server.requestCount)
    }

    @Test
    fun repository_handlesMissingSession_authFailure_backendUnavailable_andInvalidResponses() = runTest(testDispatcher) {
        // 1. Missing patient session -> fails without network call
        sessionManager.clearSession()
        val missingSession = repository.requestResearchPrediction(
            domain = AiPredictionDomain.FOOD_RECOMMENDATION,
            request = ResearchPredictionRequest(syntheticData = true)
        )
        assertTrue(missingSession.isFailure)
        assertEquals(0, server.requestCount)

        // Restore session for HTTP error tests
        sessionManager.saveSession("patient-uuid-123", "patient-token-abc")

        // 2. Backend unavailable (503 on status)
        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"detail":"Unavailable"}"""))
        val unavailable = repository.requestResearchPrediction(
            domain = AiPredictionDomain.FOOD_RECOMMENDATION,
            request = ResearchPredictionRequest(syntheticData = true)
        )
        assertTrue(unavailable.isFailure)

        // 3. Authentication failure (401 on predict)
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"overall_status":"available","safety":{"research_predictions_enabled":true,"patient_predictions_enabled":false}}"""
            )
        )
        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"detail":"Unauthorized"}"""))
        val authFail = repository.requestResearchPrediction(
            domain = AiPredictionDomain.FOOD_RECOMMENDATION,
            request = ResearchPredictionRequest(syntheticData = true)
        )
        assertTrue(authFail.isFailure)

        // 4. Invalid response format (malformed JSON)
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"overall_status":"available","safety":{"research_predictions_enabled":true,"patient_predictions_enabled":false}}"""
            )
        )
        server.enqueue(MockResponse().setResponseCode(200).setBody("not-json"))
        val invalidJson = repository.requestResearchPrediction(
            domain = AiPredictionDomain.FOOD_RECOMMENDATION,
            request = ResearchPredictionRequest(syntheticData = true)
        )
        assertTrue(invalidJson.isFailure)

        // 5. Missing response fields -> parsedFoodResult is null
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"overall_status":"available","safety":{"research_predictions_enabled":true,"patient_predictions_enabled":false}}"""
            )
        )
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"patient_id":"patient-uuid-123","model_name":"food_recommendation","prediction_status":"success"}"""
            )
        )
        val missingFields = repository.requestResearchPrediction(
            domain = AiPredictionDomain.FOOD_RECOMMENDATION,
            request = ResearchPredictionRequest(syntheticData = true)
        )
        assertTrue(missingFields.isSuccess)
        assertNull(missingFields.getOrNull()?.parsedFoodResult)
    }

    @Test
    fun viewModel_foodErrorState_setsErrorMessage_andKeepsInferenceDisabled() = runTest(testDispatcher) {
        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"detail":"Unavailable"}"""))

        val viewModel = AiPredictionViewModel()
        viewModel.configureRepository(repository)
        viewModel.loadSafetyStatus(AiPredictionDomain.FOOD_RECOMMENDATION)
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.uiState.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertFalse(viewModel.uiState.isLoading)
        assertFalse(viewModel.uiState.isInferenceEnabled)
        assertNotNull(viewModel.uiState.errorMessage)
        assertNull(viewModel.uiState.predictionResponse)
    }

    @Test
    fun viewModel_foodHistory_handlesEmpty_successPagination_errorAndRetry() = runTest(testDispatcher) {
        val viewModel = AiPredictionViewModel()
        viewModel.configureRepository(repository)

        // 1. Error state -> sets historyErrorMessage
        server.enqueue(MockResponse().setResponseCode(500).setBody("""{"detail":"Server error"}"""))
        viewModel.loadFoodPredictionHistory(limit = 1)
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.uiState.isHistoryLoading) return@repeat
            Thread.sleep(25)
        }
        assertFalse(viewModel.uiState.isHistoryLoading)
        assertNotNull(viewModel.uiState.historyErrorMessage)
        assertTrue(viewModel.uiState.historyItems.isEmpty())

        // 2. Retry -> Empty history
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"items":[],"total":0,"limit":1,"offset":0,"has_more":false,"research_only":true}"""
            )
        )
        viewModel.loadFoodPredictionHistory(limit = 1)
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.uiState.isHistoryLoading) return@repeat
            Thread.sleep(25)
        }
        assertNull(viewModel.uiState.historyErrorMessage)
        assertEquals(0, viewModel.uiState.historyTotal)
        assertTrue(viewModel.uiState.historyItems.isEmpty())

        // 3. Success page 1 + Load More page 2
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [{
                    "prediction_id": "pred-2",
                    "model_name": "food_recommendation",
                    "prediction_status": "success",
                    "predicted_class": 1,
                    "predicted_label": "ordered",
                    "prediction_probability": 0.87,
                    "research_only": true,
                    "clinical_use_allowed": false,
                    "created_at": "2026-12-16T10:00:00Z"
                  }],
                  "total": 2,
                  "limit": 1,
                  "offset": 0,
                  "has_more": true,
                  "research_only": true
                }
                """.trimIndent()
            )
        )
        viewModel.loadFoodPredictionHistory(limit = 1)
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.uiState.isHistoryLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals(1, viewModel.uiState.historyItems.size)
        assertTrue(viewModel.uiState.hasMoreHistory)
        assertTrue(viewModel.uiState.historyItems[0].researchOnly)
        assertFalse(viewModel.uiState.historyItems[0].clinicalUseAllowed)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [{
                    "prediction_id": "pred-1",
                    "model_name": "food_recommendation",
                    "prediction_status": "success",
                    "predicted_class": 0,
                    "predicted_label": "not_ordered",
                    "prediction_probability": 0.21,
                    "research_only": true,
                    "clinical_use_allowed": false,
                    "created_at": "2026-12-16T09:00:00Z"
                  }],
                  "total": 2,
                  "limit": 1,
                  "offset": 1,
                  "has_more": false,
                  "research_only": true
                }
                """.trimIndent()
            )
        )
        viewModel.loadMoreFoodPredictionHistory(limit = 1)
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.uiState.isLoadingMoreHistory) return@repeat
            Thread.sleep(25)
        }
        assertEquals(2, viewModel.uiState.historyItems.size)
        assertFalse(viewModel.uiState.hasMoreHistory)
        assertEquals("pred-1", viewModel.uiState.historyItems[1].predictionId)
    }
}
