package com.example.nutricare

import com.example.nutricare.data.AdminRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.AdminApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.admin.AdminDoctorViewModel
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
import org.junit.Before
import org.junit.Test

private class AssignTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class AssignTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class AdminPatientAssignmentTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var viewModel: AdminDoctorViewModel

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()

        val sessionManager = SessionManager(
            store = AssignTestKeyValueStore(),
            cipher = AssignTestTokenCipher()
        )
        sessionManager.saveSession("admin-1", "admin-token", role = "admin")

        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = server.url("/").toString()
        )
        val repo = AdminRepository(sessionManager, retrofit.create(AdminApiService::class.java))
        viewModel = AdminDoctorViewModel(repo)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        server.shutdown()
    }

    @Test
    fun adminViewModel_loadsRegisteredPatients_andAssignsDoctor() = runTest(testDispatcher) {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                [{
                  "patient_id": "pat-1",
                  "full_name": "V6 Patient",
                  "email": "v6@example.com",
                  "assigned_doctor_id": null,
                  "assigned_doctor_name": null
                }]
                """.trimIndent()
            )
        )
        viewModel.loadRegisteredPatients()
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.isLoading) return@repeat
            Thread.sleep(25)
        }
        assertEquals(1, viewModel.registeredPatients.size)
        assertNull(viewModel.registeredPatients[0].assignedDoctorId)

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "message": "Doctor assigned to patient successfully",
                  "patient": {
                    "patient_id": "pat-1",
                    "full_name": "V6 Patient",
                    "email": "v6@example.com",
                    "assigned_doctor_id": "doc-1",
                    "assigned_doctor_name": "Dr. One",
                    "health_survey_completed": true,
                    "diet_survey_completed": true
                  }
                }
                """.trimIndent()
            )
        )
        viewModel.assignDoctorToPatient("pat-1", "doc-1")
        repeat(40) {
            advanceUntilIdle()
            if (!viewModel.isAssigning) return@repeat
            Thread.sleep(25)
        }
        assertEquals("doc-1", viewModel.selectedPatient?.assignedDoctorId)
        assertEquals("doc-1", viewModel.registeredPatients[0].assignedDoctorId)
        assertNotNull(viewModel.assignmentSuccessMessage)
    }
}
