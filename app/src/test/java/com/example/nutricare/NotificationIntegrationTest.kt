package com.example.nutricare

import com.example.nutricare.data.NotificationRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.NotificationApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.notifications.ReminderScheduler
import com.example.nutricare.ui.notifications.NotificationViewModel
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

private class NotifTestKeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class NotifTestTokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class NotificationIntegrationTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var sessionManager: SessionManager
    private lateinit var repository: NotificationRepository

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()

        sessionManager = SessionManager(
            store = NotifTestKeyValueStore(),
            cipher = NotifTestTokenCipher()
        )
        sessionManager.saveSession("patient-uuid-123", "patient-token-abc")

        val retrofit = RetrofitClient.createRetrofit(
            sessionManager = sessionManager,
            baseUrl = server.url("/").toString()
        )
        repository = NotificationRepository(
            sessionManager = sessionManager,
            apiService = retrofit.create(NotificationApiService::class.java)
        )
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        server.shutdown()
    }

    @Test
    fun viewModel_loadsHistoryUnreadCount_andMarksAsRead() = runTest(testDispatcher) {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "notifications": [
                    {
                      "id": "n-1",
                      "user_id": "patient-uuid-123",
                      "recipient_role": "patient",
                      "event_type": "meal_reminder",
                      "title": "Breakfast Reminder",
                      "message": "Log your breakfast",
                      "is_read": false
                    }
                  ],
                  "unread_count": 1
                }
                """.trimIndent()
            )
        )
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id": "n-1",
                  "user_id": "patient-uuid-123",
                  "recipient_role": "patient",
                  "event_type": "meal_reminder",
                  "title": "Breakfast Reminder",
                  "message": "Log your breakfast",
                  "is_read": true
                }
                """.trimIndent()
            )
        )

        val vm = NotificationViewModel()
        vm.configureRepository(repository)
        vm.loadNotifications()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isLoading) return@repeat
            Thread.sleep(25)
        }

        assertEquals(1, vm.notifications.size)
        assertEquals(1, vm.unreadCount)
        assertFalse(vm.notifications.first().isRead)

        vm.markAsRead("n-1")
        repeat(40) {
            advanceUntilIdle()
            if (vm.unreadCount == 0) return@repeat
            Thread.sleep(25)
        }

        assertEquals(0, vm.unreadCount)
        assertTrue(vm.notifications.first().isRead)
    }

    @Test
    fun repository_registersFcmToken_andBlocksWhenSessionCleared() = runTest(testDispatcher) {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"id":"t-1","user_id":"patient-uuid-123","platform":"android","is_active":true}"""
            )
        )

        val ok = repository.registerDeviceToken("fcm-token-1234567890")
        assertTrue(ok.isSuccess)
        val req = server.takeRequest()
        assertEquals("Bearer patient-token-abc", req.getHeader("Authorization"))

        sessionManager.clearSession()
        val failed = repository.registerDeviceToken("fcm-token-1234567890")
        assertTrue(failed.isFailure)
    }

    @Test
    fun reminderScheduler_parsesConfigurableHhMmTimes() {
        assertEquals(8 to 15, ReminderScheduler.parseHhMm("08:15"))
        assertEquals(20 to 30, ReminderScheduler.parseHhMm("20:30"))
        assertNull(ReminderScheduler.parseHhMm("25:00"))
        assertNull(ReminderScheduler.parseHhMm(""))
    }
}
