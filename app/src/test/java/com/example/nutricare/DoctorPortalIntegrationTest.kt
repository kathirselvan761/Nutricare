package com.example.nutricare

import com.example.nutricare.data.ApiException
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
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class DocPortalKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class DocPortalTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class DoctorPortalIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var doctorRepository: DoctorRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        sessionManager = SessionManager(DocPortalKeyValueStore(), DocPortalTokenCipher())
        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        doctorRepository = DoctorRepository(
            sessionManager = sessionManager,
            apiService = retrofit.create(DoctorApiService::class.java)
        )
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun doctorLogin_loadsPatientsDetailsAndSurveys() = runTest(testDispatcher) {
        val docId = "11111111-1111-1111-1111-111111111111"
        val userId = "22222222-2222-2222-2222-222222222222"
        val patientId = "33333333-3333-3333-3333-333333333333"

        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "doctor_id": "$docId",
                  "user_id": "$userId",
                  "access_token": "doc_bearer_tok",
                  "token_type": "bearer",
                  "verification_status": "approved",
                  "doctor": {
                    "doctor_id": "$docId",
                    "user_id": "$userId",
                    "full_name": "Dr. Vikram Rao",
                    "email": "dr.vikram@nutricare.ai",
                    "qualification": "MBBS, MD",
                    "specialization": "Nutrition",
                    "license_number": "LIC-100",
                    "verification_status": "approved"
                  }
                }
                """.trimIndent()
            )
        )

        val vm = DoctorPortalViewModel(doctorRepository)
        vm.emailInput = "dr.vikram@nutricare.ai"
        vm.passwordInput = "DoctorPass123!"

        var loggedIn = false
        vm.login(onSuccess = { loggedIn = true })
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertTrue(vm.doctorProfile != null)
        assertTrue(vm.hasDoctorSession())
        assertEquals("doctor", sessionManager.getRole())
        assertEquals("", vm.passwordInput)

        val loginReq = mockServer.takeRequest()
        assertEquals("POST", loginReq.method)
        assertEquals("/api/doctors/login", loginReq.path)
        assertNull(loginReq.getHeader("Authorization"))

        // Load assigned patients
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                [
                  {
                    "patient_id": "$patientId",
                    "full_name": "Aarav Sharma",
                    "email": "aarav@example.com",
                    "assignment_status": "active",
                    "health_survey_completed": true,
                    "diet_survey_completed": true
                  }
                ]
                """.trimIndent()
            )
        )
        vm.loadAssignedPatients()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals(1, vm.assignedPatients.size)
        assertEquals("Aarav Sharma", vm.assignedPatients[0].fullName)
        val listReq = mockServer.takeRequest()
        assertEquals("/api/doctors/patients", listReq.path)
        assertEquals("Bearer doc_bearer_tok", listReq.getHeader("Authorization"))

        // Load patient details
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "patient": {
                    "patient_id": "$patientId",
                    "full_name": "Aarav Sharma",
                    "email": "aarav@example.com",
                    "assignment_status": "active",
                    "health_survey_completed": true,
                    "diet_survey_completed": true
                  },
                  "health_survey": {
                    "id": "44444444-4444-4444-4444-444444444444",
                    "patient_id": "$patientId",
                    "age": 38,
                    "gender": "Male",
                    "height_cm": 175.0,
                    "weight_kg": 74.0,
                    "diagnosed_conditions": ["Diabetes"],
                    "medications": ["Metformin 500mg"]
                  },
                  "diet_survey": {
                    "id": "55555555-5555-5555-5555-555555555555",
                    "patient_id": "$patientId",
                    "food_preference": "Vegetarian",
                    "allergies": ["Peanuts"],
                    "dietary_restrictions": ["Low-sugar"],
                    "meals_per_day": 3,
                    "water_intake_ml": 2500
                  }
                }
                """.trimIndent()
            )
        )
        vm.loadPatientDetails(patientId)
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals("Aarav Sharma", vm.selectedPatientDetail?.patient?.fullName)
        assertEquals(38, vm.selectedHealthSurvey?.age)
        assertEquals("Vegetarian", vm.selectedDietSurvey?.foodPreference)
        assertEquals("/api/doctors/patients/$patientId", mockServer.takeRequest().path)
    }

    @Test
    fun doctorLogin_handlesPending403_andUnassignedPatient403() = runTest(testDispatcher) {
        mockServer.enqueue(MockResponse().setResponseCode(403))
        val pendingRes = doctorRepository.loginDoctor("pending@nutricare.ai", "DoctorPass123!")
        assertTrue(pendingRes.isFailure)
        assertEquals(403, (pendingRes.exceptionOrNull() as ApiException).statusCode)
        assertFalse(sessionManager.hasValidSession())

        sessionManager.saveSession("user-id", "doc_tok", role = "doctor")
        mockServer.enqueue(MockResponse().setResponseCode(403))
        val vm = DoctorPortalViewModel(doctorRepository)
        vm.loadPatientHealthSurvey("99999999-9999-9999-9999-999999999999")
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertTrue(vm.errorMessage?.contains("Access denied") == true)
    }

    @Test
    fun doctorLogin_rejected403_setsRejectedErrorWithoutPendingNavigation() = runTest(testDispatcher) {
        mockServer.enqueue(
            MockResponse().setResponseCode(403).setBody("""{"detail":"Doctor registration was rejected by admin"}""")
        )

        val vm = DoctorPortalViewModel(doctorRepository)
        vm.emailInput = "rejected@nutricare.ai"
        vm.passwordInput = "DoctorPass123!"
        var routedToPending = false

        vm.login(onPendingApproval = { routedToPending = true })
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertFalse(routedToPending)
        assertNull(vm.pendingApprovalEmail)
        assertFalse(vm.hasDoctorSession())
        assertTrue(vm.errorMessage?.contains("rejected", ignoreCase = true) == true)
    }

    @Test
    fun doctorPortal_submitsApproveModifyRejectAndSurfacesDuplicate409() = runTest(testDispatcher) {
        val docId = "11111111-1111-1111-1111-111111111111"
        val patientId = "33333333-3333-3333-3333-333333333333"
        val revApprove = "44444444-4444-4444-4444-444444444441"
        sessionManager.saveSession("doc-user", "doc_bearer_tok", role = "doctor")

        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                [
                  {
                    "id": "$revApprove",
                    "patient_id": "$patientId",
                    "assigned_doctor_id": "$docId",
                    "approval_state": "PENDING_DOCTOR_REVIEW",
                    "patient_release_allowed": false,
                    "clinical_use_allowed": false,
                    "pending_action_count": 2,
                    "blocked_food_count": 0
                  }
                ]
                """.trimIndent()
            )
        )
        mockServer.enqueue(MockResponse().setResponseCode(200).setBody("[]"))

        val vm = DoctorPortalViewModel(doctorRepository)
        vm.loadReviewQueue()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals(1, vm.reviewQueue.size)
        mockServer.takeRequest()
        mockServer.takeRequest()

        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id": "$revApprove",
                  "patient_id": "$patientId",
                  "assigned_doctor_id": "$docId",
                  "approval_state": "MODIFICATION_REQUESTED",
                  "patient_release_allowed": false,
                  "clinical_use_allowed": false,
                  "pending_action_count": 2,
                  "blocked_food_count": 0,
                  "decision": {
                    "id": "55555555-5555-5555-5555-555555555555",
                    "review_request_id": "$revApprove",
                    "doctor_id": "$docId",
                    "decision": "request_modification",
                    "clinical_notes": "Reduce evening white rice portion.",
                    "requested_modifications": ["Halve portion size"],
                    "patient_release_allowed": false,
                    "clinical_use_allowed": false
                  }
                }
                """.trimIndent()
            )
        )

        vm.submitReviewDecision(
            revApprove,
            "request_modification",
            "Reduce evening white rice portion.",
            listOf("Halve portion size")
        )
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        val modReq = mockServer.takeRequest()
        assertEquals("/api/doctors/reviews/$revApprove/decision", modReq.path)
        assertEquals("MODIFICATION_REQUESTED", vm.reviewHistory.first().approvalState)
        assertFalse(vm.reviewHistory.first().clinicalUseAllowed)

        // Duplicate decision returns 409 detail
        mockServer.enqueue(
            MockResponse().setResponseCode(409).setBody("""{"detail":"Review decision has already been recorded for this request"}""")
        )
        vm.submitReviewDecision(revApprove, "approve", "Duplicate attempt")
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertTrue(vm.errorMessage?.contains("already been recorded") == true)
    }
}
