package com.example.nutricare

import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.dashboard.DashboardViewModel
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
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class PatV9KeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class PatV9TokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class PatientRecommendationsViewModelTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var viewModel: DashboardViewModel

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()

        val sessionManager = SessionManager(
            store = PatV9KeyValueStore(),
            cipher = PatV9TokenCipher()
        )
        sessionManager.saveSession("pat-1", "pat-token", role = "patient")

        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = server.url("/").toString()
        )
        val patientApi = retrofit.create(PatientApiService::class.java)
        val sessionRepo = SessionRepository(sessionManager, patientApi)
        val profileRepo = PatientProfileRepository(patientApi)
        val authRepo = AuthRepository(sessionManager, patientApi)
        viewModel = DashboardViewModel(sessionRepo, profileRepo, authRepo)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        server.shutdown()
    }

    @Test
    fun loadRecommendations_emptyState_andErrorRetry_thenDetail() = runTest(testDispatcher) {
        var failListCall = true
        var returnEmpty = true

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path ?: ""
                return when {
                    path == "/api/patients/me/recommendations" && request.method == "GET" -> {
                        if (failListCall) {
                            MockResponse().setResponseCode(500).setBody("""{"detail":"Server error"}""")
                        } else if (returnEmpty) {
                            MockResponse().setResponseCode(200).setBody("[]")
                        } else {
                            MockResponse().setResponseCode(200).setBody(
                                """
                                [
                                  {
                                    "recommendation_id": "rec-1",
                                    "title": "Balanced Low-GI Plan",
                                    "summary": "Whole foods and hydration",
                                    "dietary_objective": "Glycemic control",
                                    "start_date": "2026-12-17",
                                    "end_date": "2026-12-31",
                                    "status": "SUBMITTED",
                                    "doctor_comments": "Walk 30 mins daily",
                                    "doctor_name": "Dr. Priya",
                                    "doctor_specialization": "Clinical Nutrition",
                                    "submitted_at": "2026-12-16T16:40:00Z",
                                    "meals": [
                                      {
                                        "meal_type": "Breakfast",
                                        "meal_time": "08:00 AM",
                                        "food_name": "Vegetable Oats Porridge",
                                        "quantity": 1.0,
                                        "unit": "bowl",
                                        "preparation_notes": "Minimal salt",
                                        "additional_notes": "Add flax seeds",
                                        "sort_order": 0
                                      }
                                    ]
                                  }
                                ]
                                """.trimIndent()
                            )
                        }
                    }
                    path == "/api/patients/me/recommendations/rec-1" && request.method == "GET" -> {
                        MockResponse().setResponseCode(200).setBody(
                            """
                            {
                              "recommendation_id": "rec-1",
                              "title": "Balanced Low-GI Plan",
                              "summary": "Whole foods and hydration",
                              "dietary_objective": "Glycemic control",
                              "start_date": "2026-12-17",
                              "end_date": "2026-12-31",
                              "status": "SUBMITTED",
                              "doctor_comments": "Walk 30 mins daily",
                              "doctor_name": "Dr. Priya",
                              "doctor_specialization": "Clinical Nutrition",
                              "submitted_at": "2026-12-16T16:40:00Z",
                              "meals": [
                                {
                                  "meal_type": "Breakfast",
                                  "meal_time": "08:00 AM",
                                  "food_name": "Vegetable Oats Porridge",
                                  "quantity": 1.0,
                                  "unit": "bowl",
                                  "preparation_notes": "Minimal salt",
                                  "additional_notes": "Add flax seeds",
                                  "sort_order": 0
                                }
                              ]
                            }
                            """.trimIndent()
                        )
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        // 1. Error state
        viewModel.loadRecommendations()
        waitForListIdle()
        assertNotNull(viewModel.recommendationsError)
        assertTrue(viewModel.recommendations.isEmpty())

        // 2. Retry -> Empty state
        failListCall = false
        viewModel.loadRecommendations()
        waitForListIdle()
        assertNull(viewModel.recommendationsError)
        assertTrue(viewModel.recommendations.isEmpty())

        // 3. Populated list -> Select & load detail
        returnEmpty = false
        viewModel.loadRecommendations()
        waitForListIdle()
        assertEquals(1, viewModel.recommendations.size)
        val rec = viewModel.recommendations.first()
        assertEquals("Balanced Low-GI Plan", rec.title)

        viewModel.selectRecommendation(rec)
        viewModel.loadRecommendationDetail(rec.recommendationId)
        waitForDetailIdle()

        val detail = viewModel.selectedRecommendation
        assertNotNull(detail)
        assertEquals("Dr. Priya", detail?.doctorName)
        assertEquals("Walk 30 mins daily", detail?.doctorComments)
        assertEquals(1, detail?.meals?.size)
        assertEquals("Vegetable Oats Porridge", detail?.meals?.first()?.foodName)

        // 4. Clear selection returns to list state
        viewModel.clearSelectedRecommendation()
        assertNull(viewModel.selectedRecommendation)
    }

    private fun kotlinx.coroutines.test.TestScope.waitForListIdle() {
        repeat(60) {
            advanceUntilIdle()
            if (!viewModel.isRecommendationsLoading) return@repeat
            Thread.sleep(25)
        }
        advanceUntilIdle()
    }

    private fun kotlinx.coroutines.test.TestScope.waitForDetailIdle() {
        repeat(60) {
            advanceUntilIdle()
            if (!viewModel.isRecommendationDetailLoading) return@repeat
            Thread.sleep(25)
        }
        advanceUntilIdle()
    }
}
