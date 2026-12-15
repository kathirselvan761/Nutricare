package com.example.nutricare.data

import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.remote.NotificationApiService
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.model.DeviceTokenRegisterRequest
import com.example.nutricare.model.DeviceTokenResponse
import com.example.nutricare.model.NotificationDto
import com.example.nutricare.model.NotificationListResponse
import com.example.nutricare.model.NotificationPreferencesDto
import com.example.nutricare.model.NotificationPreferencesUpdateRequest
import com.example.nutricare.model.UnreadCountResponse

class NotificationRepository(
    private val sessionManager: SessionManager,
    private val apiService: NotificationApiService
) {

    fun hasActiveSession(): Boolean = sessionManager.hasValidSession()

    suspend fun fetchNotifications(): Result<NotificationListResponse> {
        if (!sessionManager.hasValidSession()) {
            return Result.failure(ApiException(401, "Session required to load notifications."))
        }
        return try {
            val response = apiService.getNotifications()
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(ApiException(response.code(), "Failed to load notifications (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            SafeLogger.e("Notification fetch error", e)
            Result.failure(e)
        }
    }

    suspend fun fetchUnreadCount(): Result<UnreadCountResponse> {
        if (!sessionManager.hasValidSession()) {
            return Result.failure(ApiException(401, "Session required."))
        }
        return try {
            val response = apiService.getUnreadCount()
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(ApiException(response.code(), "Failed to fetch unread count (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            SafeLogger.e("Unread count error", e)
            Result.failure(e)
        }
    }

    suspend fun markAsRead(notificationId: String): Result<NotificationDto> {
        return try {
            val response = apiService.markAsRead(notificationId)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(ApiException(response.code(), "Unable to mark notification as read (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            SafeLogger.e("Mark read error", e)
            Result.failure(e)
        }
    }

    suspend fun deleteNotification(notificationId: String): Result<Unit> {
        return try {
            val response = apiService.deleteNotification(notificationId)
            if (response.isSuccessful) {
                Result.success(Unit)
            } else {
                Result.failure(ApiException(response.code(), "Unable to delete notification (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            SafeLogger.e("Delete notification error", e)
            Result.failure(e)
        }
    }

    suspend fun fetchPreferences(): Result<NotificationPreferencesDto> {
        return try {
            val response = apiService.getPreferences()
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(ApiException(response.code(), "Unable to load notification preferences (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            SafeLogger.e("Fetch preferences error", e)
            Result.failure(e)
        }
    }

    suspend fun updatePreferences(
        request: NotificationPreferencesUpdateRequest
    ): Result<NotificationPreferencesDto> {
        return try {
            val response = apiService.updatePreferences(request)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(ApiException(response.code(), "Unable to save notification preferences (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            SafeLogger.e("Update preferences error", e)
            Result.failure(e)
        }
    }

    suspend fun registerDeviceToken(fcmToken: String): Result<DeviceTokenResponse> {
        if (!sessionManager.hasValidSession()) {
            return Result.failure(ApiException(401, "No active session for FCM token registration."))
        }
        return try {
            val response = apiService.registerDeviceToken(DeviceTokenRegisterRequest(fcmToken = fcmToken))
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(ApiException(response.code(), "Failed to register FCM token (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            SafeLogger.e("Device token registration error", e)
            Result.failure(e)
        }
    }
}
