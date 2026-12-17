package com.example.nutricare.notifications

import android.app.NotificationManager
import android.content.Context
import androidx.core.app.NotificationCompat
import com.example.nutricare.R
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.data.remote.SafeLogger
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class NutriCareFirebaseMessagingService : FirebaseMessagingService() {

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        SafeLogger.d("FCM token refreshed")
        val repo = RetrofitClient.getNotificationRepository(applicationContext)
        if (repo.hasActiveSession()) {
            serviceScope.launch {
                repo.registerDeviceToken(token)
            }
        }
    }

    override fun onMessageReceived(remoteMessage: RemoteMessage) {
        super.onMessageReceived(remoteMessage)
        NotificationPermissionHandler.ensureNotificationChannels(applicationContext)

        if (!NotificationPermissionHandler.hasNotificationPermission(applicationContext)) {
            return
        }

        val title = remoteMessage.notification?.title
            ?: remoteMessage.data["title"]
            ?: "NutriCare AI"
        val body = remoteMessage.notification?.body
            ?: remoteMessage.data["body"]
            ?: "You have a new notification."

        val notification = NotificationCompat.Builder(
            applicationContext,
            NotificationPermissionHandler.CHANNEL_GENERAL
        )
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(body)
            .setAutoCancel(true)
            .build()

        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager
        manager?.notify(System.currentTimeMillis().toInt(), notification)
    }
}
