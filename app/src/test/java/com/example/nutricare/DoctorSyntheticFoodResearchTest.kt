package com.example.nutricare

import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.doctor.DoctorPortalViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class SynthFoodKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class SynthFoodTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class DoctorSyntheticFoodResearchTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var viewModel: DoctorPortalViewModel
    private val recordedRequests = mutableListOf<Pair<String, String>>()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()

        val sessionManager = SessionManager(
            store = SynthFoodKeyValueStore(),
            cipher = SynthFoodTokenCipher()
        )
        sessionManager.saveSession("doctor-user-id", "doctor-token", role = "doctor")

        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = server.url("/").toString()
        )
        val repo = DoctorRepository(sessionManager, retrofit.create(DoctorApiService::class.java))
        viewModel = DoctorPortalViewModel(repo)
    }

    @After
    fun tearDown() {
        server.shutdown()
        Dispatchers.resetMain()
    }

    @Test
    fun loadCatalogAndRunSyntheticPredictionUpdatesStateAndHistory() = runTest(testDispatcher) {
        var historyCalls = 0
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path ?: ""
                val body = request.body.readUtf8()
                recordedRequests.add(path to body)
                return when {
                    path.startsWith("/api/ai/research/food-catalog") -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "dish_names": ["aloo gobi", "dal makhani"],
                              "cuisine_types": ["north_indian", "ambiguous"],
                              "synthetic_profiles": [
                                {"id": "default_research_profile", "label": "Synthetic Adult (Hypertension)"}
                              ],
                              "research_only": true
                            }
                            """.trimIndent()
                        )

                    path == "/api/ai/research/food-prediction" && request.method == "POST" -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "prediction_id": "pred-101",
                              "patient_id": "pat-1",
                              "model_name": "food_recommendation",
                              "model_version": "optimized_lightgbm",
                              "dish_name": "dal makhani",
                              "cuisine_type": "north_indian",
                              "predicted_class": 0,
                              "predicted_label": "not_ordered",
                              "class_probabilities": {"0": 0.62, "1": 0.38},
                              "prediction_probability": 0.38,
                              "interpretation": "Class 0: NOT ORDERED – Predicted synthetic ordering behaviour only.",
                              "synthetic_data": true,
                              "research_only": true,
                              "clinical_use_allowed": false,
                              "patient_consumption_allowed": false,
                              "prediction_status": "success",
                              "execution_time": 0.04,
                              "created_at": "2026-12-17T08:00:00Z",
                              "safety_notice": "AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION."
                            }
                            """.trimIndent()
                        )

                    path.startsWith("/api/doctors/patients/pat-1/ai-research/food-predictions") -> {
                        historyCalls += 1
                        val itemsJson = if (historyCalls == 1) {
                            "[]"
                        } else {
                            """
                            [
                              {
                                "prediction_id": "pred-101",
                                "model_name": "food_recommendation",
                                "prediction_status": "success",
                                "dish_name": "dal makhani",
                                "cuisine_type": "north_indian",
                                "predicted_class": 0,
                                "predicted_label": "not_ordered",
                                "prediction_probability": 0.38,
                                "interpretation": "Class 0: NOT ORDERED",
                                "research_only": true,
                                "clinical_use_allowed": false,
                                "created_at": "2026-12-17T08:00:00Z"
                              }
                            ]
                            """.trimIndent()
                        }
                        MockResponse().setResponseCode(200).setBody(
                            """
                            {
                              "items": $itemsJson,
                              "total": ${if (historyCalls == 1) 0 else 1},
                              "limit": 20,
                              "offset": 0,
                              "has_more": false,
                              "research_only": true
                            }
                            """.trimIndent()
                        )
                    }

                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        viewModel.loadPatientAiPredictions("pat-1")
        repeat(40) {
            advanceUntilIdle()
            if (viewModel.availableResearchDishes.isNotEmpty() && !viewModel.isAiPredictionsLoading) {
                return@repeat
            }
            Thread.sleep(50)
        }
        advanceUntilIdle()

        assertEquals(listOf("aloo gobi", "dal makhani"), viewModel.availableResearchDishes)
        assertEquals(listOf("north_indian", "ambiguous"), viewModel.availableResearchCuisines)
        assertEquals("aloo gobi", viewModel.selectedResearchDish)
        assertTrue(viewModel.selectedPatientAiPredictions.isEmpty())

        viewModel.selectResearchDish("dal makhani")
        viewModel.selectResearchCuisine("north_indian")
        viewModel.runSyntheticFoodPrediction("pat-1")
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.isRunningSyntheticPrediction &&
                !viewModel.isAiPredictionsLoading &&
                viewModel.latestSyntheticPrediction != null &&
                viewModel.selectedPatientAiPredictions.isNotEmpty()
            ) {
                return@repeat
            }
            Thread.sleep(50)
        }
        advanceUntilIdle()

        assertNull(viewModel.syntheticPredictionError)
        assertFalse(viewModel.isRunningSyntheticPrediction)
        assertNotNull(viewModel.latestSyntheticPrediction)
        assertEquals("pred-101", viewModel.latestSyntheticPrediction?.predictionId)
        assertEquals(1, viewModel.selectedPatientAiPredictions.size)
        assertEquals("dal makhani", viewModel.selectedPatientAiPredictions.first().dishName)

        val postCall = recordedRequests.first { it.first == "/api/ai/research/food-prediction" }
        assertTrue(postCall.second.contains("\"synthetic_data\":true"))
        assertTrue(postCall.second.contains("\"dish_name\":\"dal makhani\""))
    }
}
