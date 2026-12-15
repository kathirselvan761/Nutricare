package com.example.nutricare.notifications

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.core.content.ContextCompat

object NotificationPermissionHandler {

    const val CHANNEL_GENERAL = "nutricare_general"
    const val CHANNEL_REMINDERS = "nutricare_reminders"

    fun hasNotificationPermission(context: Context): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
        } else {
            true
        }
    }

    fun ensureNotificationChannels(context: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager
                ?: return
            val generalChannel = NotificationChannel(
                CHANNEL_GENERAL,
                "NutriCare Alerts",
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = "Account, survey, and appointment notifications"
            }
            val reminderChannel = NotificationChannel(
                CHANNEL_REMINDERS,
                "NutriCare Reminders",
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = "Meal, hydration, and health survey reminders"
            }
            manager.createNotificationChannel(generalChannel)
            manager.createNotificationChannel(reminderChannel)
        }
    }
}

@Composable
fun RequestNotificationPermissionEffect(
    onResult: (Boolean) -> Unit = {}
) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        val launcher = rememberLauncherForActivityResult(
            contract = ActivityResultContracts.RequestPermission(),
            onResult = onResult
        )
        LaunchedEffect(Unit) {
            launcher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    } else {
        LaunchedEffect(Unit) {
            onResult(true)
        }
    }
}
