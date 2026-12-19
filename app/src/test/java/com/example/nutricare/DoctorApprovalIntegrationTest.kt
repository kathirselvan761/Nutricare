package com.example.nutricare

import com.example.nutricare.data.AdminRepository
import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.AdminApiService
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.admin.AdminDoctorViewModel
import com.example.nutricare.ui.doctor.DoctorRegistrationViewModel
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
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class DocApprovalKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class DocApprovalTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class DoctorApprovalIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var adminRepository: AdminRepository
    private lateinit var doctorRepository: DoctorRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        sessionManager = SessionManager(DocApprovalKeyValueStore(), DocApprovalTokenCipher())
        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        adminRepository = AdminRepository(sessionManager, retrofit.create(AdminApiService::class.java))
        doctorRepository = DoctorRepository(sessionManager, retrofit.create(DoctorApiService::class.java))
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun adminDoctorViewModel_loadsPendingDetails_andApprovesDoctor() = runTest(testDispatcher) {
        val docId = "11111111-2222-3333-4444-555555555555"
        val userId = "66666666-7777-8888-9999-000000000000"
        sessionManager.saveSession("admin-id", "admin_bearer_tok", role = "admin")

        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                [
                  {
                    "doctor_id": "$docId",
                    "user_id": "$userId",
                    "full_name": "Dr. Asha Menon",
                    "email": "dr.asha@nutricare.ai",
                    "qualification": "MBBS, MD",
                    "specialization": "Clinical Dietetics",
                    "license_number": "MED-2026-001",
                    "verification_status": "pending"
                  }
                ]
                """.trimIndent()
            )
        )

        val vm = AdminDoctorViewModel(adminRepository)
        vm.loadPendingDoctors()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertEquals(1, vm.pendingDoctors.size)
        assertEquals("Dr. Asha Menon", vm.pendingDoctors[0].fullName)
        assertEquals("/api/admin/doctors/pending", mockServer.takeRequest().path)

        // Load details
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "doctor_id": "$docId",
                  "user_id": "$userId",
                  "full_name": "Dr. Asha Menon",
                  "email": "dr.asha@nutricare.ai",
                  "qualification": "MBBS, MD",
                  "specialization": "Clinical Dietetics",
                  "license_number": "MED-2026-001",
                  "verification_status": "pending"
                }
                """.trimIndent()
            )
        )
        vm.loadDoctorDetails(docId)
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals("MED-2026-001", vm.selectedDoctor?.licenseNumber)
        assertEquals("/api/admin/doctors/$docId", mockServer.takeRequest().path)

        // Approve doctor -> updates selectedDoctor, removes from pendingDoctors, adds to approvedDoctors
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "message": "Doctor approved successfully",
                  "doctor": {
                    "doctor_id": "$docId",
                    "user_id": "$userId",
                    "full_name": "Dr. Asha Menon",
                    "email": "dr.asha@nutricare.ai",
                    "qualification": "MBBS, MD",
                    "specialization": "Clinical Dietetics",
                    "license_number": "MED-2026-001",
                    "verification_status": "approved"
                  }
                }
                """.trimIndent()
            )
        )

        vm.approveDoctor(docId)
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isApproving) return@repeat
            Thread.sleep(25)
        }

        val approveReq = mockServer.takeRequest()
        assertEquals("POST", approveReq.method)
        assertEquals("/api/admin/doctors/$docId/approve", approveReq.path)
        assertEquals("Bearer admin_bearer_tok", approveReq.getHeader("Authorization"))
        assertEquals("approved", vm.selectedDoctor?.verificationStatus)
        assertTrue(vm.pendingDoctors.isEmpty())
        assertEquals(1, vm.approvedDoctors.size)
        assertEquals("Doctor approved successfully", vm.approvalSuccessMessage)
    }

    @Test
    fun adminDoctorViewModel_handlesApiError403() = runTest(testDispatcher) {
        sessionManager.saveSession("patient-id", "patient_tok", role = "patient")
        mockServer.enqueue(MockResponse().setResponseCode(403))

        val vm = AdminDoctorViewModel(adminRepository)
        vm.loadPendingDoctors()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertTrue(vm.errorMessage?.contains("Admin privileges required") == true)
    }

    @Test
    fun doctorRegistrationViewModel_registersPendingDoctor_withoutAuthHeader() = runTest(testDispatcher) {
        val docId = "11111111-2222-3333-4444-555555555555"
        val userId = "66666666-7777-8888-9999-000000000000"
        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "doctor_id": "$docId",
                  "user_id": "$userId",
                  "access_token": "doc_pending_tok",
                  "token_type": "bearer",
                  "verification_status": "pending",
                  "doctor": {
                    "doctor_id": "$docId",
                    "user_id": "$userId",
                    "full_name": "Dr. Asha Menon",
                    "email": "dr.asha@nutricare.ai",
                    "qualification": "MBBS, MD",
                    "specialization": "Clinical Dietetics",
                    "license_number": "MED-2026-001",
                    "verification_status": "pending"
                  }
                }
                """.trimIndent()
            )
        )

        val vm = DoctorRegistrationViewModel(doctorRepository)
        vm.fullName = "Dr. Asha Menon"
        vm.email = "dr.asha@nutricare.ai"
        vm.qualification = "MBBS, MD"
        vm.specialization = "Clinical Dietetics"
        vm.licenseNumber = "MED-2026-001"
        vm.password = "DoctorPass123!"
        vm.confirmPassword = "DoctorPass123!"

        vm.registerDoctor()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        val req = mockServer.takeRequest()
        assertEquals("POST", req.method)
        assertEquals("/api/doctors/register", req.path)
        assertNull(req.getHeader("Authorization"))
        assertNotNull(vm.registeredDoctor)
        assertEquals("pending", vm.registeredDoctor?.verificationStatus)
        assertEquals("", vm.password)
        assertTrue(vm.successMessage?.contains("pending admin approval") == true)
    }

    @Test
    fun adminDoctorViewModel_rejectsDoctor_andHandlesDuplicate409() = runTest(testDispatcher) {
        val docId = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        val userId = "11111111-2222-3333-4444-555555555555"
        sessionManager.saveSession("admin-id", "admin_bearer_tok", role = "admin")

        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                [
                  {
                    "doctor_id": "$docId",
                    "user_id": "$userId",
                    "full_name": "Dr. Kavya Nair",
                    "email": "dr.kavya@clinic.org",
                    "qualification": "MBBS, DNB",
                    "specialization": "Internal Medicine",
                    "license_number": "MED-REJ-001",
                    "verification_status": "pending"
                  }
                ]
                """.trimIndent()
            )
        )
        val vm = AdminDoctorViewModel(adminRepository)
        vm.loadPendingDoctors()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals(1, vm.pendingDoctors.size)
        assertEquals("/api/admin/doctors/pending", mockServer.takeRequest().path)

        mockServer.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "message": "Doctor registration rejected",
                  "doctor": {
                    "doctor_id": "$docId",
                    "user_id": "$userId",
                    "full_name": "Dr. Kavya Nair",
                    "email": "dr.kavya@clinic.org",
                    "qualification": "MBBS, DNB",
                    "specialization": "Internal Medicine",
                    "license_number": "MED-REJ-001",
                    "verification_status": "rejected"
                  }
                }
                """.trimIndent()
            )
        )
        vm.rejectDoctor(docId)
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isApproving) return@repeat
            Thread.sleep(25)
        }

        val rejReq = mockServer.takeRequest()
        assertEquals("POST", rejReq.method)
        assertEquals("/api/admin/doctors/$docId/reject", rejReq.path)
        assertEquals("rejected", vm.selectedDoctor?.verificationStatus)
        assertTrue(vm.pendingDoctors.isEmpty())
        assertTrue(vm.approvedDoctors.isEmpty())
        assertEquals("Doctor registration rejected", vm.approvalSuccessMessage)

        // Duplicate rejection or approval -> 409 detail surfaced in errorMessage
        mockServer.enqueue(
            MockResponse().setResponseCode(409).setBody("""{"detail":"Doctor registration is already rejected"}""")
        )
        vm.approveDoctor(docId)
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isApproving) return@repeat
            Thread.sleep(25)
        }
        assertEquals("/api/admin/doctors/$docId/approve", mockServer.takeRequest().path)
        assertTrue(vm.errorMessage?.contains("already rejected") == true)
    }
}
