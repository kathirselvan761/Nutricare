package com.example.nutricare

import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.NutritionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.DietaryMonitoringCreateRequest
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.FoodActionCategory
import com.example.nutricare.data.remote.FoodLogCreateRequest
import com.example.nutricare.data.remote.NotificationCreateRequest
import com.example.nutricare.data.remote.NotificationPreferenceUpdateRequest
import com.example.nutricare.data.remote.NutritionApiService
import com.example.nutricare.data.remote.RetrofitClient
import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class InMemoryStore : KeyValueStore {
    private val map = mutableMapOf<String, String>()
    override fun getString(key: String): String? = map[key]
    override fun putString(key: String, value: String) { map[key] = value }
    override fun clear() { map.clear() }
}

private class PassthroughCipher : TokenCipher {
    override fun encrypt(plainText: String): String = plainText
    override fun decrypt(cipherText: String): String = cipherText
}

class EndToEndPatientAndDoctorIntegrationTest {

    private lateinit var server: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var nutritionRepo: NutritionRepository
    private lateinit var doctorRepo: DoctorRepository

    @Before
    fun setup() {
        server = MockWebServer()
        server.start()
        sessionManager = SessionManager(InMemoryStore(), PassthroughCipher())
        sessionManager.saveSession("patient-uuid-1", "tok-test-123", "patient")
        val retrofit = RetrofitClient.createRetrofit(sessionManager, server.url("/").toString())
        nutritionRepo = NutritionRepository(retrofit.create(NutritionApiService::class.java))
        doctorRepo = DoctorRepository(sessionManager, retrofit.create(DoctorApiService::class.java))
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun foodActionCategoriesMapAllFiveApiEnumValues() {
        assertEquals(FoodActionCategory.RETAIN, FoodActionCategory.fromWire("RETAIN_CANDIDATE"))
        assertEquals(FoodActionCategory.MODIFY, FoodActionCategory.fromWire("MODIFY_CANDIDATE"))
        assertEquals(FoodActionCategory.REDUCE, FoodActionCategory.fromWire("REDUCE_CANDIDATE"))
        assertEquals(FoodActionCategory.REPLACE, FoodActionCategory.fromWire("REPLACE_CANDIDATE"))
        assertEquals(FoodActionCategory.BLOCK, FoodActionCategory.fromWire("BLOCK_OR_AVOID"))
        assertEquals(FoodActionCategory.BLOCK, FoodActionCategory.fromWire("UNKNOWN_VALUE"))
    }

    @Test
    fun patientNutritionAnalysisAndNotificationPersistenceFlow() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id":"log-1","patient_id":"p1","meal_date":"2026-12-17","meal_type":"breakfast",
                  "food_name":"Steamed Idli","quantity":100.0,"quantity_unit":"g","created_at":"2026-12-17T08:00:00Z"
                }
                """.trimIndent()
            )
        )
        val logRes = nutritionRepo.createFoodLog(
            FoodLogCreateRequest("2026-12-17", "breakfast", "Steamed Idli", 100.0, "g")
        )
        assertTrue(logRes.isSuccess)
        assertEquals("Steamed Idli", logRes.getOrThrow().foodName)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "analysis_id":"an-1","meal_plan_id":"mp-1","review_request_id":"rev-1",
                  "approval_state":"PENDING_DOCTOR_REVIEW","clinical_use_allowed":false,
                  "patient_facing_rag_allowed":false,"live_ml_predictions_allowed":false
                }
                """.trimIndent()
            )
        )
        val analysisRes = nutritionRepo.runCompleteAnalysis("Analyze breakfast")
        assertTrue(analysisRes.isSuccess)
        assertFalse(analysisRes.getOrThrow().clinicalUseAllowed)
        assertEquals("PENDING_DOCTOR_REVIEW", analysisRes.getOrThrow().approvalState)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id":"mon-1","patient_id":"p1","log_date":"2026-12-17","water_intake_ml":2000,
                  "activity_minutes":30,"meal_completion_rate":0.67,
                  "experimental_ml_predictions_used":false,"clinical_use_allowed":false,
                  "created_at":"2026-12-17T10:00:00Z"
                }
                """.trimIndent()
            )
        )
        val monRes = nutritionRepo.saveDailyMonitoring(
            DietaryMonitoringCreateRequest("2026-12-17", 2000, 30)
        )
        assertTrue(monRes.isSuccess)
        assertFalse(monRes.getOrThrow().clinicalUseAllowed)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id":"notif-1","user_id":"p1","notification_type":"WATER_REMINDER",
                  "title":"Hydration","message":"Drink water",
                  "lock_screen_safe_summary":"NutriCare reminder: hydration check-in.",
                  "is_read":false,"is_cancelled":false,"created_at":"2026-12-17T10:00:00Z"
                }
                """.trimIndent()
            )
        )
        val notifRes = nutritionRepo.createNotification(
            NotificationCreateRequest("WATER_REMINDER", "Hydration", "Drink water")
        )
        assertTrue(notifRes.isSuccess)
        assertFalse(notifRes.getOrThrow().isRead)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id":"pref-1","user_id":"p1","meal_reminders_enabled":true,
                  "water_reminders_enabled":false,"food_log_reminders_enabled":true,
                  "doctor_updates_enabled":true,"updated_at":"2026-12-17T10:00:00Z"
                }
                """.trimIndent()
            )
        )
        val prefRes = nutritionRepo.updatePreferences(
            NotificationPreferenceUpdateRequest(waterRemindersEnabled = false)
        )
        assertTrue(prefRes.isSuccess)
        assertFalse(prefRes.getOrThrow().waterRemindersEnabled)
    }

    @Test
    fun doctorReviewDecisionPreservesClinicalLock() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id":"rev-1","patient_id":"p1","approval_state":"APPROVED_FOR_EDUCATIONAL_REVIEW",
                  "patient_release_allowed":true,"clinical_use_allowed":false,
                  "pending_action_count":2,"blocked_food_count":1,
                  "checklist":[],"missing_information":[],
                  "created_at":"2026-12-17T08:00:00Z","updated_at":"2026-12-17T09:00:00Z",
                  "decision":{
                    "id":"dec-1","review_request_id":"rev-1","doctor_id":"d1",
                    "decision":"approve","clinical_notes":"Educational sign-off",
                    "requested_modifications":[],"patient_release_allowed":true,
                    "clinical_use_allowed":false,"decided_at":"2026-12-17T09:00:00Z"
                  }
                }
                """.trimIndent()
            )
        )
        val res = doctorRepo.submitReviewDecision("rev-1", "approve", "Educational sign-off")
        assertTrue(res.isSuccess)
        assertEquals("APPROVED_FOR_EDUCATIONAL_REVIEW", res.getOrThrow().approvalState)
        assertFalse(res.getOrThrow().clinicalUseAllowed)
        assertFalse(res.getOrThrow().decision!!.clinicalUseAllowed)
    }

    @Test
    fun mlStatusDiseaseAndFoodAlternativesPreserveClinicalLocks() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "service_status":"healthy","total_models":3,"loaded_models":3,"total_input_features":50,
                  "research_proxy_enabled":false,"live_patient_ml_predictions_allowed":false,"clinical_use_allowed":false,
                  "educational_notes":{"food_recommendation":"Not nutritional suitability."}
                }
                """.trimIndent()
            )
        )
        val mlRes = nutritionRepo.getMlStatus()
        assertTrue(mlRes.isSuccess)
        assertEquals(3, mlRes.getOrThrow().loadedModels)
        assertEquals(50, mlRes.getOrThrow().totalInputFeatures)
        assertFalse(mlRes.getOrThrow().clinicalUseAllowed)
        assertFalse(mlRes.getOrThrow().livePatientMlPredictionsAllowed)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "status":"REVIEW_REQUIRED","disease_name":"type2_diabetes",
                  "description":"Educational overview","clinical_use_allowed":false
                }
                """.trimIndent()
            )
        )
        val disRes = nutritionRepo.explainDisease("type2_diabetes")
        assertTrue(disRes.isSuccess)
        assertEquals("REVIEW_REQUIRED", disRes.getOrThrow().status)
        assertFalse(disRes.getOrThrow().clinicalUseAllowed)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "status":"INSUFFICIENT_EVIDENCE","current_food":"Unknown Dish",
                  "alternatives":[],"doctor_review_required":true,"clinical_use_allowed":false
                }
                """.trimIndent()
            )
        )
        val altRes = nutritionRepo.getFoodAlternatives("Unknown Dish")
        assertTrue(altRes.isSuccess)
        assertEquals("INSUFFICIENT_EVIDENCE", altRes.getOrThrow().status)
        assertFalse(altRes.getOrThrow().clinicalUseAllowed)
    }
}
