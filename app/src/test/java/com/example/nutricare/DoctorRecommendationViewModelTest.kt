package com.example.nutricare

import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.doctor.DoctorEditableMeal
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
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class DocV8KeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class DocV8TokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class DoctorRecommendationViewModelTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var viewModel: DoctorPortalViewModel

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()

        val sessionManager = SessionManager(
            store = DocV8KeyValueStore(),
            cipher = DocV8TokenCipher()
        )
        sessionManager.saveSession("doc-user-1", "doc-token", role = "doctor")

        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = server.url("/").toString()
        )
        val repo = DoctorRepository(sessionManager, retrofit.create(DoctorApiService::class.java))
        viewModel = DoctorPortalViewModel(repo)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        server.shutdown()
    }

    @Test
    fun formValidationAndMealManagementWorkCorrectly() {
        viewModel.startNewRecommendation()
        assertNotNull(viewModel.validateRecommendationForm(requireMeals = false))

        viewModel.recTitle = "Low Sodium Plan"
        viewModel.recStartDate = "2026-12-20"
        viewModel.recEndDate = "2026-12-10"
        assertNotNull(viewModel.validateRecommendationForm(requireMeals = false))

        viewModel.recEndDate = "2026-12-30"
        assertNull(viewModel.validateRecommendationForm(requireMeals = false))
        assertNotNull(viewModel.validateRecommendationForm(requireMeals = true))

        // Add meal
        viewModel.addMealToDraft(
            DoctorEditableMeal(
                mealType = "Breakfast",
                mealTime = "08:00 AM",
                foodName = "Oats Porridge",
                quantityText = "1",
                unit = "bowl"
            )
        )
        assertEquals(1, viewModel.recMeals.size)
        assertNull(viewModel.validateRecommendationForm(requireMeals = true))

        // Edit meal
        val updatedMeal = viewModel.recMeals.first().copy(foodName = "Ragi Oats Porridge")
        viewModel.updateMealInDraft(0, updatedMeal)
        assertEquals("Ragi Oats Porridge", viewModel.recMeals.first().foodName)

        // Remove meal
        viewModel.removeMealFromDraft(0)
        assertEquals(0, viewModel.recMeals.size)
    }

    @Test
    fun saveDraftReopenEditAndSubmitRecommendationFlow() = runTest(testDispatcher) {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path ?: ""
                return when {
                    path == "/api/doctors/patients/pat-1/recommendations" && request.method == "POST" -> {
                        MockResponse().setResponseCode(201).setBody(
                            """
                            {
                              "id": "rec-1",
                              "patient_id": "pat-1",
                              "doctor_id": "doc-1",
                              "title": "Balanced Plan",
                              "summary": "Balanced macros",
                              "dietary_objective": "Glycemic stability",
                              "start_date": "2026-12-17",
                              "end_date": "2026-12-31",
                              "status": "DRAFT",
                              "doctor_comments": "Drink water",
                              "meals": [
                                {
                                  "id": "meal-1",
                                  "recommendation_id": "rec-1",
                                  "meal_type": "Breakfast",
                                  "meal_time": "08:00 AM",
                                  "food_name": "Oats",
                                  "quantity": 1.0,
                                  "unit": "bowl",
                                  "sort_order": 0
                                }
                              ]
                            }
                            """.trimIndent()
                        )
                    }
                    path == "/api/doctors/patients/pat-1/recommendations/rec-1" && request.method == "PUT" -> {
                        MockResponse().setResponseCode(200).setBody(
                            """
                            {
                              "id": "rec-1",
                              "patient_id": "pat-1",
                              "doctor_id": "doc-1",
                              "title": "Balanced Plan Updated",
                              "status": "DRAFT",
                              "meals": [
                                {
                                  "id": "meal-1",
                                  "recommendation_id": "rec-1",
                                  "meal_type": "Breakfast",
                                  "food_name": "Oats",
                                  "sort_order": 0
                                }
                              ]
                            }
                            """.trimIndent()
                        )
                    }
                    path == "/api/doctors/patients/pat-1/recommendations/rec-1/submit" && request.method == "POST" -> {
                        MockResponse().setResponseCode(200).setBody(
                            """
                            {
                              "id": "rec-1",
                              "patient_id": "pat-1",
                              "doctor_id": "doc-1",
                              "title": "Balanced Plan Updated",
                              "status": "SUBMITTED",
                              "submitted_at": "2026-12-16T16:30:00Z",
                              "meals": [
                                {
                                  "id": "meal-1",
                                  "recommendation_id": "rec-1",
                                  "meal_type": "Breakfast",
                                  "food_name": "Oats",
                                  "sort_order": 0
                                }
                              ]
                            }
                            """.trimIndent()
                        )
                    }
                    path == "/api/doctors/patients/pat-1/recommendations" && request.method == "GET" -> {
                        MockResponse().setResponseCode(200).setBody("[]")
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        // 1. Save new draft
        viewModel.startNewRecommendation()
        viewModel.recTitle = "Balanced Plan"
        viewModel.recDietaryObjective = "Glycemic stability"
        viewModel.addMealToDraft(DoctorEditableMeal(mealType = "Breakfast", foodName = "Oats"))
        viewModel.saveDraftRecommendation("pat-1")
        waitForSaveIdle()

        assertEquals("rec-1", viewModel.editingRecommendationId)
        assertEquals("DRAFT", viewModel.editingRecommendationStatus)
        assertEquals("Draft saved successfully.", viewModel.recommendationSaveSuccess)
        assertNull(viewModel.recommendationSaveError)

        // 2. Edit and submit
        viewModel.recTitle = "Balanced Plan Updated"
        viewModel.submitRecommendation("pat-1")
        waitForSaveIdle()

        assertEquals("SUBMITTED", viewModel.editingRecommendationStatus)
        assertNotNull(viewModel.editingSubmittedAt)
        assertEquals("Dietary recommendation submitted.", viewModel.recommendationSaveSuccess)

        // 3. Submitted recommendation is immutable in ViewModel
        viewModel.addMealToDraft(DoctorEditableMeal(mealType = "Lunch", foodName = "Khichdi"))
        assertEquals(1, viewModel.recMeals.size)
        viewModel.saveDraftRecommendation("pat-1")
        assertTrue(viewModel.recommendationSaveError?.contains("immutable") == true)
    }

    private fun kotlinx.coroutines.test.TestScope.waitForSaveIdle() {
        repeat(60) {
            advanceUntilIdle()
            if (!viewModel.isSavingRecommendation &&
                (viewModel.recommendationSaveSuccess != null || viewModel.recommendationSaveError != null)
            ) {
                return@repeat
            }
            Thread.sleep(25)
        }
        advanceUntilIdle()
    }
}
