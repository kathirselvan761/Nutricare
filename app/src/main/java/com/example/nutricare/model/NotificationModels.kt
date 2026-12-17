package com.example.nutricare.model

import com.google.gson.annotations.SerializedName

data class NotificationDto(
    @SerializedName("id")
    val id: String = "",
    @SerializedName("user_id")
    val userId: String = "",
    @SerializedName("recipient_role")
    val recipientRole: String = "",
    @SerializedName("event_type")
    val eventType: String = "",
    @SerializedName("title")
    val title: String = "",
    @SerializedName("message")
    val message: String = "",
    @SerializedName("is_read")
    val isRead: Boolean = false,
    @SerializedName("read_at")
    val readAt: String? = null,
    @SerializedName("created_at")
    val createdAt: String? = null
)

data class NotificationListResponse(
    @SerializedName("notifications")
    val notifications: List<NotificationDto> = emptyList(),
    @SerializedName("unread_count")
    val unreadCount: Int = 0
)

data class UnreadCountResponse(
    @SerializedName("unread_count")
    val unreadCount: Int = 0
)

data class NotificationPreferencesDto(
    @SerializedName("user_id")
    val userId: String = "",
    @SerializedName("push_enabled")
    val pushEnabled: Boolean = true,
    @SerializedName("meal_reminders_enabled")
    val mealRemindersEnabled: Boolean = true,
    @SerializedName("water_reminders_enabled")
    val waterRemindersEnabled: Boolean = true,
    @SerializedName("survey_reminders_enabled")
    val surveyRemindersEnabled: Boolean = true,
    @SerializedName("appointment_updates_enabled")
    val appointmentUpdatesEnabled: Boolean = true,
    @SerializedName("system_alerts_enabled")
    val systemAlertsEnabled: Boolean = true,
    @SerializedName("breakfast_time")
    val breakfastTime: String? = null,
    @SerializedName("lunch_time")
    val lunchTime: String? = null,
    @SerializedName("dinner_time")
    val dinnerTime: String? = null,
    @SerializedName("water_interval_minutes")
    val waterIntervalMinutes: Int? = null
)

data class NotificationPreferencesUpdateRequest(
    @SerializedName("push_enabled")
    val pushEnabled: Boolean? = null,
    @SerializedName("meal_reminders_enabled")
    val mealRemindersEnabled: Boolean? = null,
    @SerializedName("water_reminders_enabled")
    val waterRemindersEnabled: Boolean? = null,
    @SerializedName("survey_reminders_enabled")
    val surveyRemindersEnabled: Boolean? = null,
    @SerializedName("appointment_updates_enabled")
    val appointmentUpdatesEnabled: Boolean? = null,
    @SerializedName("system_alerts_enabled")
    val systemAlertsEnabled: Boolean? = null,
    @SerializedName("breakfast_time")
    val breakfastTime: String? = null,
    @SerializedName("lunch_time")
    val lunchTime: String? = null,
    @SerializedName("dinner_time")
    val dinnerTime: String? = null,
    @SerializedName("water_interval_minutes")
    val waterIntervalMinutes: Int? = null
)

data class DeviceTokenRegisterRequest(
    @SerializedName("fcm_token")
    val fcmToken: String,
    @SerializedName("platform")
    val platform: String = "android"
)

data class DeviceTokenResponse(
    @SerializedName("id")
    val id: String = "",
    @SerializedName("user_id")
    val userId: String = "",
    @SerializedName("platform")
    val platform: String = "android",
    @SerializedName("is_active")
    val isActive: Boolean = true
)

data class LocalReminderConfig(
    val breakfastEnabled: Boolean = false,
    val breakfastTime: String = "",
    val lunchEnabled: Boolean = false,
    val lunchTime: String = "",
    val dinnerEnabled: Boolean = false,
    val dinnerTime: String = "",
    val waterEnabled: Boolean = false,
    val waterIntervalMinutes: Int = 120,
    val healthSurveyEnabled: Boolean = false,
    val healthSurveyIntervalDays: Int = 7
)
