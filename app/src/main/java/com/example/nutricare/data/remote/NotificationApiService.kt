package com.example.nutricare.data.remote

import com.example.nutricare.model.DeviceTokenRegisterRequest
import com.example.nutricare.model.DeviceTokenResponse
import com.example.nutricare.model.NotificationDto
import com.example.nutricare.model.NotificationListResponse
import com.example.nutricare.model.NotificationPreferencesDto
import com.example.nutricare.model.NotificationPreferencesUpdateRequest
import com.example.nutricare.model.UnreadCountResponse
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path

interface NotificationApiService {

    @GET("api/notifications")
    suspend fun getNotifications(): Response<NotificationListResponse>

    @GET("api/notifications/unread-count")
    suspend fun getUnreadCount(): Response<UnreadCountResponse>

    @PATCH("api/notifications/{notificationId}/read")
    suspend fun markAsRead(
        @Path("notificationId") notificationId: String
    ): Response<NotificationDto>

    @DELETE("api/notifications/{notificationId}")
    suspend fun deleteNotification(
        @Path("notificationId") notificationId: String
    ): Response<Unit>

    @GET("api/notifications/preferences")
    suspend fun getPreferences(): Response<NotificationPreferencesDto>

    @PUT("api/notifications/preferences")
    suspend fun updatePreferences(
        @Body request: NotificationPreferencesUpdateRequest
    ): Response<NotificationPreferencesDto>

    @POST("api/notifications/device-tokens")
    suspend fun registerDeviceToken(
        @Body request: DeviceTokenRegisterRequest
    ): Response<DeviceTokenResponse>
}
