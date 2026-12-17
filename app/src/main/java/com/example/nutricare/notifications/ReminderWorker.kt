package com.example.nutricare.notifications

import android.app.NotificationManager
import android.content.Context
import androidx.core.app.NotificationCompat
import androidx.work.Worker
import androidx.work.WorkerParameters
import com.example.nutricare.R

class ReminderWorker(
    appContext: Context,
    workerParams: WorkerParameters
) : Worker(appContext, workerParams) {

    override fun doWork(): Result {
        NotificationPermissionHandler.ensureNotificationChannels(applicationContext)
        if (!NotificationPermissionHandler.hasNotificationPermission(applicationContext)) {
            return Result.success()
        }

        val title = inputData.getString(KEY_TITLE) ?: "NutriCare Reminder"
        val message = inputData.getString(KEY_MESSAGE) ?: "Check your daily nutrition routine."
        val notificationId = inputData.getInt(KEY_NOTIFICATION_ID, 1001)

        val notification = NotificationCompat.Builder(
            applicationContext,
            NotificationPermissionHandler.CHANNEL_REMINDERS
        )
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(message)
            .setAutoCancel(true)
            .build()

        val manager = applicationContext.getSystemService(Context.NOTIFICATION_SERVICE)
            as? NotificationManager
        manager?.notify(notificationId, notification)
        return Result.success()
    }

    companion object {
        const val KEY_TITLE = "reminder_title"
        const val KEY_MESSAGE = "reminder_message"
        const val KEY_NOTIFICATION_ID = "reminder_notification_id"
    }
}
