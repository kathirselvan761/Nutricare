package com.example.nutricare.ui.dashboard

import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.data.remote.NotificationPreferenceUpdateRequest
import com.example.nutricare.notifications.NutricareNotificationHelper

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotificationScreen(
    viewModel: PatientCareViewModel,
    onNavigateBack: () -> Unit
) {
    val context = LocalContext.current
    val state by viewModel.uiState.collectAsState()
    var hasPermission by remember { mutableStateOf(NutricareNotificationHelper.hasNotificationPermission(context)) }
    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        hasPermission = granted
    }

    LaunchedEffect(Unit) {
        NutricareNotificationHelper.ensureChannel(context)
        viewModel.loadNotificationsAndPreferences()
    }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Notifications & Reminders", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.loadNotificationsAndPreferences() }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = DarkGreen)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp)
        ) {
            Surface(color = BadgeBg, shape = RoundedCornerShape(16.dp)) {
                Text(
                    text = "PERSISTENT REMINDERS & REVIEW UPDATES",
                    color = DarkGreen,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = "Lock-screen alerts omit sensitive medical conditions and never schedule medications.",
                fontSize = 12.sp,
                color = Color.DarkGray
            )
            Spacer(modifier = Modifier.height(10.dp))

            if (!hasPermission && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = Color(0xFFFFF8E1)),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text("Allow Android reminders", fontSize = 13.sp, modifier = Modifier.weight(1f))
                        TextButton(onClick = { permissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS) }) {
                            Text("Enable")
                        }
                    }
                }
                Spacer(modifier = Modifier.height(10.dp))
            }

            if (state.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen)
                Spacer(modifier = Modifier.height(10.dp))
            }
            state.errorMessage?.let { err ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(err, color = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.padding(12.dp))
                }
                Spacer(modifier = Modifier.height(10.dp))
            }

            // Quick reminder creators
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(
                    onClick = {
                        viewModel.createReminderNotification(
                            type = "WATER_REMINDER",
                            title = "Hydration Check-In",
                            message = "Time to log your afternoon water intake.",
                            dedupKey = "water-quick-reminder"
                        ) { created ->
                            NutricareNotificationHelper.scheduleReminder(
                                context,
                                created.id.hashCode(),
                                5000L,
                                created.title,
                                created.lockScreenSafeSummary
                            )
                        }
                    },
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Add Water Alert", fontSize = 12.sp)
                }
                OutlinedButton(
                    onClick = {
                        viewModel.createReminderNotification(
                            type = "MEAL_REMINDER",
                            title = "Meal Check-In",
                            message = "Record your meal log for educational analysis.",
                            dedupKey = "meal-quick-reminder"
                        ) { created ->
                            NutricareNotificationHelper.scheduleReminder(
                                context,
                                created.id.hashCode(),
                                5000L,
                                created.title,
                                created.lockScreenSafeSummary
                            )
                        }
                    },
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Add Meal Alert", fontSize = 12.sp)
                }
            }

            // Notification Preferences
            state.notificationPreferences?.let { prefs ->
                Spacer(modifier = Modifier.height(12.dp))
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text("Notification Preferences", fontWeight = FontWeight.Bold, color = DarkGreen, fontSize = 15.sp)
                        PreferenceSwitchRow("Meal Reminders", prefs.mealRemindersEnabled) {
                            viewModel.updatePreferences(NotificationPreferenceUpdateRequest(mealRemindersEnabled = it))
                        }
                        PreferenceSwitchRow("Water Reminders", prefs.waterRemindersEnabled) {
                            viewModel.updatePreferences(NotificationPreferenceUpdateRequest(waterRemindersEnabled = it))
                        }
                        PreferenceSwitchRow("Food Log Reminders", prefs.foodLogRemindersEnabled) {
                            viewModel.updatePreferences(NotificationPreferenceUpdateRequest(foodLogRemindersEnabled = it))
                        }
                        PreferenceSwitchRow("Doctor Review Updates", prefs.doctorUpdatesEnabled) {
                            viewModel.updatePreferences(NotificationPreferenceUpdateRequest(doctorUpdatesEnabled = it))
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))
            Text("Inbox (${state.notifications.size})", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
            Spacer(modifier = Modifier.height(8.dp))

            state.notifications.forEach { item ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(
                        containerColor = if (item.isRead) Color(0xFFF6F8F6) else Color.White
                    )
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Default.Notifications, contentDescription = null, tint = DarkGreen)
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = item.title,
                                fontWeight = FontWeight.Bold,
                                color = DarkGreen,
                                modifier = Modifier.weight(1f)
                            )
                            Text(
                                text = if (item.isRead) "Read" else "Unread",
                                fontSize = 11.sp,
                                color = if (item.isRead) Color.Gray else Color(0xFF2E7D32)
                            )
                        }
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(item.message, fontSize = 13.sp, color = Color.DarkGray)
                        Text("Lock screen: ${item.lockScreenSafeSummary}", fontSize = 11.sp, color = Color.Gray)
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                            if (!item.isRead) {
                                TextButton(onClick = { viewModel.markNotificationRead(item.id) }) { Text("Mark Read") }
                            }
                            TextButton(onClick = { viewModel.cancelNotification(item.id) }) { Text("Cancel") }
                        }
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
            }
            Spacer(modifier = Modifier.height(28.dp))
        }
    }
}

@Composable
private fun PreferenceSwitchRow(label: String, checked: Boolean, onCheckedChange: (Boolean) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(label, fontSize = 13.sp, color = Color.DarkGray)
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}
