package com.example.nutricare

import com.example.nutricare.data.AdminRepository
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.AdminApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.admin.AdminAuthViewModel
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

private class AdminTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class AdminTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class AdminAuthIntegrationTest {

    private lateinit var mockServer: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var adminRepository: AdminRepository

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        mockServer = MockWebServer()
        mockServer.start()

        sessionManager = SessionManager(AdminTestKeyValueStore(), AdminTestTokenCipher())
        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = mockServer.url("/").toString()
        )
        adminRepository = AdminRepository(
            sessionManager = sessionManager,
            apiService = retrofit.create(AdminApiService::class.java)
        )
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        mockServer.shutdown()
    }

    @Test
    fun adminLogin_storesAdminSession_omitsAuthHeader_andLoadsOverview() = runTest(testDispatcher) {
        val adminUuid = "aaaaaaaa-1111-2222-3333-bbbbbbbbbbbb"
        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "admin_id": "$adminUuid",
                      "access_token": "admin_secret_token",
                      "token_type": "bearer",
                      "profile": {
                        "id": "$adminUuid",
                        "full_name": "System Admin",
                        "email": "admin@nutricare.ai",
                        "role": "admin",
                        "is_active": true
                      }
                    }
                    """.trimIndent()
                )
        )
        mockServer.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "admin_id": "$adminUuid",
                      "email": "admin@nutricare.ai",
                      "role": "admin",
                      "total_patients": 7,
                      "total_health_surveys": 2,
                      "total_diet_surveys": 4
                    }
                    """.trimIndent()
                )
        )

        val vm = AdminAuthViewModel(adminRepository)
        vm.emailInput = "admin@nutricare.ai"
        vm.passwordInput = "AdminPassword123!"

        var loginOk = false
        vm.login { loginOk = true }
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertTrue(loginOk)
        assertTrue(vm.hasAdminSession())
        assertEquals("admin", sessionManager.getRole())
        assertEquals("", vm.passwordInput)
        assertEquals(7, vm.overview?.totalPatients)

        val loginReq = mockServer.takeRequest()
        assertEquals("POST", loginReq.method)
        assertEquals("/api/admin/login", loginReq.path)
        assertNull(loginReq.getHeader("Authorization"))

        val overviewReq = mockServer.takeRequest()
        assertEquals("GET", overviewReq.method)
        assertEquals("/api/admin/overview", overviewReq.path)
        assertEquals("Bearer admin_secret_token", overviewReq.getHeader("Authorization"))
    }

    @Test
    fun adminLogin_rejectsInvalidCredentials_andPatientRole403() = runTest(testDispatcher) {
        mockServer.enqueue(MockResponse().setResponseCode(401))
        val unauthRes = adminRepository.login("admin@nutricare.ai", "wrong")
        assertTrue(unauthRes.isFailure)
        assertEquals(401, (unauthRes.exceptionOrNull() as ApiException).statusCode)
        assertFalse(sessionManager.hasValidSession())

        mockServer.enqueue(MockResponse().setResponseCode(403))
        val forbiddenRes = adminRepository.login("patient@example.com", "PatientPass123!")
        assertTrue(forbiddenRes.isFailure)
        assertEquals(403, (forbiddenRes.exceptionOrNull() as ApiException).statusCode)
        assertFalse(sessionManager.hasValidSession())
    }

    @Test
    fun adminLogout_revokesSession_andClearsLocalStorage() = runTest(testDispatcher) {
        sessionManager.saveSession("aaaaaaaa-1111-2222-3333-bbbbbbbbbbbb", "admin_tok", role = "admin")
        mockServer.enqueue(MockResponse().setResponseCode(200).setBody("""{"message":"Admin session revoked successfully"}"""))

        val vm = AdminAuthViewModel(adminRepository)
        var loggedOut = false
        vm.logout { loggedOut = true }
        repeat(40) {
            advanceUntilIdle()
            if (loggedOut) return@repeat
            Thread.sleep(25)
        }

        assertTrue(loggedOut)
        assertFalse(sessionManager.hasValidSession())
        assertNull(sessionManager.getRole())
    }
}
