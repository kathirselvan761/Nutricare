package com.example.nutricare.ui.notifications

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.NotificationRepository
import com.example.nutricare.model.LocalReminderConfig
import com.example.nutricare.model.NotificationDto
import com.example.nutricare.model.NotificationPreferencesDto
import com.example.nutricare.model.NotificationPreferencesUpdateRequest
import com.example.nutricare.notifications.ReminderScheduler
import kotlinx.coroutines.launch

class NotificationViewModel : ViewModel() {

    private var repository: NotificationRepository? = null

    var notifications by mutableStateOf<List<NotificationDto>>(emptyList())
        private set

    var unreadCount by mutableStateOf(0)
        private set

    var preferences by mutableStateOf(NotificationPreferencesDto())
        private set

    var localReminders by mutableStateOf(LocalReminderConfig())
        private set

    var isLoading by mutableStateOf(false)
        private set

    var errorMessage by mutableStateOf<String?>(null)
        private set

    var statusMessage by mutableStateOf<String?>(null)
        private set

    fun configureRepository(notificationRepository: NotificationRepository) {
        if (repository == null) {
            repository = notificationRepository
        }
    }

    fun loadNotifications() {
        val repo = repository ?: return
        isLoading = true
        errorMessage = null
        viewModelScope.launch {
            repo.fetchNotifications().fold(
                onSuccess = { response ->
                    notifications = response.notifications
                    unreadCount = response.unreadCount
                    isLoading = false
                },
                onFailure = { error ->
                    isLoading = false
                    errorMessage = error.message ?: "Unable to load notifications."
                }
            )
        }
    }

    fun refreshUnreadCount() {
        val repo = repository ?: return
        viewModelScope.launch {
            repo.fetchUnreadCount().onSuccess { resp ->
                unreadCount = resp.unreadCount
            }
        }
    }

    fun markAsRead(notificationId: String) {
        val repo = repository ?: return
        viewModelScope.launch {
            repo.markAsRead(notificationId).onSuccess { updated ->
                notifications = notifications.map { item ->
                    if (item.id == notificationId) updated else item
                }
                unreadCount = notifications.count { !it.isRead }
            }.onFailure { error ->
                errorMessage = error.message
            }
        }
    }

    fun deleteNotification(notificationId: String) {
        val repo = repository ?: return
        viewModelScope.launch {
            repo.deleteNotification(notificationId).onSuccess {
                notifications = notifications.filterNot { it.id == notificationId }
                unreadCount = notifications.count { !it.isRead }
            }.onFailure { error ->
                errorMessage = error.message
            }
        }
    }

    fun loadSettings(context: Context) {
        localReminders = ReminderScheduler.loadConfig(context)
        val repo = repository ?: return
        isLoading = true
        errorMessage = null
        viewModelScope.launch {
            repo.fetchPreferences().fold(
                onSuccess = { pref ->
                    preferences = pref
                    isLoading = false
                },
                onFailure = { error ->
                    isLoading = false
                    errorMessage = error.message
                }
            )
        }
    }

    fun saveSettings(
        context: Context,
        updatedPrefs: NotificationPreferencesDto,
        updatedReminders: LocalReminderConfig
    ) {
        val repo = repository ?: return
        isLoading = true
        errorMessage = null
        statusMessage = null
        viewModelScope.launch {
            val request = NotificationPreferencesUpdateRequest(
                pushEnabled = updatedPrefs.pushEnabled,
                mealRemindersEnabled = updatedPrefs.mealRemindersEnabled,
                waterRemindersEnabled = updatedPrefs.waterRemindersEnabled,
                surveyRemindersEnabled = updatedPrefs.surveyRemindersEnabled,
                appointmentUpdatesEnabled = updatedPrefs.appointmentUpdatesEnabled,
                systemAlertsEnabled = updatedPrefs.systemAlertsEnabled,
                breakfastTime = updatedReminders.breakfastTime.ifBlank { null },
                lunchTime = updatedReminders.lunchTime.ifBlank { null },
                dinnerTime = updatedReminders.dinnerTime.ifBlank { null },
                waterIntervalMinutes = updatedReminders.waterIntervalMinutes.takeIf { it >= 15 }
            )
            repo.updatePreferences(request).fold(
                onSuccess = { saved ->
                    preferences = saved
                    localReminders = updatedReminders
                    ReminderScheduler.saveAndSchedule(context, updatedReminders)
                    isLoading = false
                    statusMessage = "Notification preferences & local reminders saved."
                },
                onFailure = { error ->
                    isLoading = false
                    errorMessage = error.message ?: "Failed to save notification settings."
                }
            )
        }
    }
}
