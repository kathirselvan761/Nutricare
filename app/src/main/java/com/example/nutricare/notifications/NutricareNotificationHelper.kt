package com.example.nutricare.notifications

import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.example.nutricare.R

object NutricareNotificationHelper {
    const val CHANNEL_ID = "nutricare_reminders"
    const val EXTRA_TITLE = "extra_title"
    const val EXTRA_SAFE_SUMMARY = "extra_safe_summary"
    const val EXTRA_NOTIFICATION_ID = "extra_notification_id"

    fun ensureChannel(context: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val existing = manager.getNotificationChannel(CHANNEL_ID)
            if (existing == null) {
                val channel = NotificationChannel(
                    CHANNEL_ID,
                    "NutriCare Reminders & Review Updates",
                    NotificationManager.IMPORTANCE_DEFAULT
                ).apply {
                    description = "Privacy-safe meal, water, logging, and clinician review status reminders"
                    lockscreenVisibility = NotificationCompat.VISIBILITY_PRIVATE
                }
                manager.createNotificationChannel(channel)
            }
        }
    }

    fun hasNotificationPermission(context: Context): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            ContextCompat.checkSelfPermission(
                context,
                android.Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
        } else {
            true
        }
    }

    fun showPrivacySafeNotification(
        context: Context,
        notificationId: Int,
        title: String,
        lockScreenSafeSummary: String
    ) {
        if (!hasNotificationPermission(context)) return
        ensureChannel(context)
        val safeSummary = lockScreenSafeSummary.ifBlank { "You have a NutriCare update ready." }
        val publicPlaceholder = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle("NutriCare")
            .setContentText("You have a NutriCare update ready.")
            .build()
        val builder = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(safeSummary)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
            .setPublicVersion(publicPlaceholder)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.notify(notificationId, builder.build())
    }

    fun scheduleReminder(
        context: Context,
        requestCode: Int,
        delayMillis: Long,
        title: String,
        lockScreenSafeSummary: String
    ) {
        ensureChannel(context)
        val intent = Intent(context, NotificationReminderReceiver::class.java).apply {
            putExtra(EXTRA_TITLE, title)
            putExtra(EXTRA_SAFE_SUMMARY, lockScreenSafeSummary)
            putExtra(EXTRA_NOTIFICATION_ID, requestCode)
        }
        val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        val pendingIntent = PendingIntent.getBroadcast(context, requestCode, intent, flags)
        val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as? AlarmManager
        val triggerAt = System.currentTimeMillis() + delayMillis.coerceAtLeast(1000L)
        alarmManager?.set(AlarmManager.RTC_WAKEUP, triggerAt, pendingIntent)
    }
}

class NotificationReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val id = intent.getIntExtra(NutricareNotificationHelper.EXTRA_NOTIFICATION_ID, 1001)
        val title = intent.getStringExtra(NutricareNotificationHelper.EXTRA_TITLE) ?: "NutriCare Reminder"
        val summary = intent.getStringExtra(NutricareNotificationHelper.EXTRA_SAFE_SUMMARY)
            ?: "Check your NutriCare log inside the app."
        NutricareNotificationHelper.showPrivacySafeNotification(context, id, title, summary)
    }
}
