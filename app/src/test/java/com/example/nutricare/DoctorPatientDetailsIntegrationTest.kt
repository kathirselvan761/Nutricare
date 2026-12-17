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

private class DocV7KeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class DocV7TokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class DoctorPatientDetailsIntegrationTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var viewModel: DoctorPortalViewModel

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()

        val sessionManager = SessionManager(
            store = DocV7KeyValueStore(),
            cipher = DocV7TokenCipher()
        )
        sessionManager.saveSession("doc-1", "doc-token", role = "doctor")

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
    fun loadPatientDetails_populatesAllSections_andHandles404PreferencesGracefully() = runTest(testDispatcher) {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path ?: ""
                return when {
                    path == "/api/doctors/patients/pat-1" -> MockResponse().setResponseCode(200).setBody(
                        """
                        {
                          "patient": {"patient_id":"pat-1","full_name":"V7 Patient","email":"v7@example.com","assignment_status":"active"},
                          "health_survey": {"id":"hs-1","patient_id":"pat-1","age":29,"gender":"Female","height_cm":162.0,"weight_kg":58.0,"diagnosed_conditions":["None"],"activity_level":"Moderately Active"},
                          "diet_survey": {"id":"ds-1","patient_id":"pat-1","food_preference":"Vegetarian","allergies":["Peanuts"],"dietary_restrictions":["Low-GI"],"meals_per_day":3,"water_intake_ml":2000}
                        }
                        """.trimIndent()
                    )
                    path == "/api/doctors/patients/pat-1/preferences" -> MockResponse().setResponseCode(404).setBody("""{"detail":"Not found"}""")
                    path == "/api/doctors/patients/pat-1/food-logs" -> MockResponse().setResponseCode(200).setBody(
                        """[{"id":"fl-1","patient_id":"pat-1","food_name":"khichdi","cuisine_type":"north_indian","meal_category":"lunch","consumed_at":"2026-12-16T12:00:00Z"}]"""
                    )
                    path == "/api/doctors/patients/pat-1/compliance-history" -> MockResponse().setResponseCode(200).setBody(
                        """[{"id":"c-1","patient_id":"pat-1","iso_year":2026,"week_of_year":50,"month":12,"health_compliance_rate":0.85}]"""
                    )
                    path == "/api/doctors/patients/pat-1/health-snapshots" -> MockResponse().setResponseCode(200).setBody(
                        """[{"id":"s-1","patient_id":"pat-1","snapshot_year":2026,"quarter":4,"current_bmi":22.5,"health_trend":"stable"}]"""
                    )
                    path.startsWith("/api/doctors/patients/pat-1/ai-research/food-predictions") -> MockResponse().setResponseCode(200).setBody(
                        """{"items":[{"prediction_id":"ai-1","model_name":"food_recommendation","prediction_status":"success","dish_name":"khichdi","cuisine_type":"north_indian","predicted_class":1,"predicted_label":"ordered","prediction_probability":0.80,"research_only":true,"clinical_use_allowed":false},{"prediction_id":"ai-2","model_name":"food_recommendation","prediction_status":"success","predicted_class":0,"predicted_label":"not_ordered","prediction_probability":0.30,"research_only":true,"clinical_use_allowed":false}],"total":2,"limit":20,"offset":0,"has_more":false,"research_only":true}"""
                    )
                    path == "/api/doctors/patients/pat-1/recommendations" -> MockResponse().setResponseCode(200).setBody("[]")
                    path == "/api/doctors/patients/pat-1/nutritional-analysis" && request.method == "POST" -> MockResponse().setResponseCode(201).setBody(
                        """{"analysis_id":"ana-1","suggestion_id":"sug-1","patient_id":"pat-1","engine_version":"nutri-engine-1.0.0","data_completeness":"complete","missing_fields":[],"bmi":22.1,"excluded_categories":[],"overall_review_status":"suitable_based_on_available_data","meal_groups":[{"meal_category":"Breakfast","items":[{"id":"item-1","food_id":"food-1","food_code":"IFCT-BRK-002","food_name":"Oats Vegetable Porridge","cuisine":"Pan-Indian","serving_size":"1 bowl (250 g)","meal_category":"Breakfast","calories":195.0,"protein_g":6.8,"carbs_g":33.5,"fat_g":3.5,"fibre_g":5.4,"dietary_category":"Vegan","allergens":["none"],"ingredients":["rolled oats"],"score":82.0,"review_status":"suitable_based_on_available_data","explanation":"Suggested because it matches preference.","data_source":"IFCT 2017","source_reference":"Ref"}]}]}"""
                    )
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        viewModel.loadPatientDetails("pat-1")
        repeat(60) {
            advanceUntilIdle()
            val done = !viewModel.isLoading && !viewModel.isPreferencesLoading &&
                !viewModel.isFoodLogsLoading && !viewModel.isComplianceLoading &&
                !viewModel.isSnapshotsLoading && !viewModel.isAiPredictionsLoading &&
                !viewModel.isRecommendationsLoading && !viewModel.isNutritionalAnalysisLoading
            if (done && viewModel.selectedPatientDetail != null) return@repeat
            Thread.sleep(25)
        }

        assertNotNull(viewModel.selectedPatientDetail)
        assertNull(viewModel.preferencesError) // 404 treated as empty
        assertNull(viewModel.selectedPatientPreferences)
        assertEquals(1, viewModel.selectedPatientFoodLogs.size)
        assertEquals(1, viewModel.selectedPatientCompliance.size)
        assertEquals(1, viewModel.selectedPatientSnapshots.size)
        assertEquals(2, viewModel.selectedPatientAiPredictions.size)
        assertEquals("khichdi", viewModel.selectedPatientAiPredictions[0].dishName)
        assertEquals("north_indian", viewModel.selectedPatientAiPredictions[0].cuisineType)
        assertNull(viewModel.selectedPatientAiPredictions[1].dishName)
        assertNull(viewModel.selectedPatientAiPredictions[1].cuisineType)
        assertTrue(viewModel.selectedPatientAiPredictions[0].researchOnly)
        assertFalse(viewModel.selectedPatientAiPredictions[0].clinicalUseAllowed)

        // Refresh Nutritional Analysis & add suggestion to draft plan
        viewModel.refreshPatientNutritionalAnalysis("pat-1")
        repeat(60) {
            advanceUntilIdle()
            if (!viewModel.isNutritionalAnalysisLoading && viewModel.selectedPatientNutritionalAnalysis != null) return@repeat
            Thread.sleep(25)
        }
        val analysis = viewModel.selectedPatientNutritionalAnalysis
        assertNotNull(analysis)
        val item = analysis!!.mealGroups.first().items.first()
        viewModel.startRecommendationFromSuggestion(item, analysis.analysisId)
        assertEquals("ana-1", viewModel.editingSourceAnalysisId)
        assertEquals(1, viewModel.recMeals.size)
        assertEquals("Oats Vegetable Porridge", viewModel.recMeals.first().foodName)
    }
}
