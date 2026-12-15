package com.example.nutricare.ui.notifications

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.notifications.NotificationPermissionHandler
import com.example.nutricare.notifications.RequestNotificationPermissionEffect
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotificationSettingsScreen(
    viewModel: NotificationViewModel,
    onNavigateBack: () -> Unit
) {
    val context = LocalContext.current
    var hasPermission by remember {
        mutableStateOf(NotificationPermissionHandler.hasNotificationPermission(context))
    }

    RequestNotificationPermissionEffect { granted ->
        hasPermission = granted
    }

    LaunchedEffect(Unit) {
        viewModel.loadSettings(context)
    }

    var prefs by remember(viewModel.preferences) { mutableStateOf(viewModel.preferences) }
    var reminders by remember(viewModel.localReminders) { mutableStateOf(viewModel.localReminders) }
    var waterIntervalText by remember(viewModel.localReminders) {
        mutableStateOf(viewModel.localReminders.waterIntervalMinutes.toString())
    }
    var surveyIntervalText by remember(viewModel.localReminders) {
        mutableStateOf(viewModel.localReminders.healthSurveyIntervalDays.toString())
    }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        "Notification Settings",
                        color = DarkGreen,
                        fontWeight = FontWeight.Bold
                    )
                },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = DarkGreen
                        )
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
                .padding(horizontal = 20.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (!hasPermission) {
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = Color(0xFFFFF4E5),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "Android notification permission is not granted. Enable notifications in system settings to receive push & local reminders.",
                        modifier = Modifier.padding(14.dp),
                        fontSize = 13.sp,
                        color = Color(0xFF92400E)
                    )
                }
            }

            FormSectionHeader(title = "Push Notification Categories")
            FormCard {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    ToggleRow("Push Notifications", prefs.pushEnabled) {
                        prefs = prefs.copy(pushEnabled = it)
                    }
                    ToggleRow("Meal Reminders", prefs.mealRemindersEnabled) {
                        prefs = prefs.copy(mealRemindersEnabled = it)
                    }
                    ToggleRow("Water Reminders", prefs.waterRemindersEnabled) {
                        prefs = prefs.copy(waterRemindersEnabled = it)
                    }
                    ToggleRow("Survey Reminders", prefs.surveyRemindersEnabled) {
                        prefs = prefs.copy(surveyRemindersEnabled = it)
                    }
                    ToggleRow("Appointment Updates", prefs.appointmentUpdatesEnabled) {
                        prefs = prefs.copy(appointmentUpdatesEnabled = it)
                    }
                    ToggleRow("System Alerts", prefs.systemAlertsEnabled) {
                        prefs = prefs.copy(systemAlertsEnabled = it)
                    }
                }
            }

            FormSectionHeader(title = "Local Reminders (WorkManager)")
            FormCard {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    ToggleRow("Breakfast Reminder", reminders.breakfastEnabled) {
                        reminders = reminders.copy(breakfastEnabled = it)
                    }
                    if (reminders.breakfastEnabled) {
                        OutlinedTextField(
                            value = reminders.breakfastTime,
                            onValueChange = { reminders = reminders.copy(breakfastTime = it) },
                            label = { Text("Breakfast Time (HH:MM, 24h)") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    ToggleRow("Lunch Reminder", reminders.lunchEnabled) {
                        reminders = reminders.copy(lunchEnabled = it)
                    }
                    if (reminders.lunchEnabled) {
                        OutlinedTextField(
                            value = reminders.lunchTime,
                            onValueChange = { reminders = reminders.copy(lunchTime = it) },
                            label = { Text("Lunch Time (HH:MM, 24h)") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    ToggleRow("Dinner Reminder", reminders.dinnerEnabled) {
                        reminders = reminders.copy(dinnerEnabled = it)
                    }
                    if (reminders.dinnerEnabled) {
                        OutlinedTextField(
                            value = reminders.dinnerTime,
                            onValueChange = { reminders = reminders.copy(dinnerTime = it) },
                            label = { Text("Dinner Time (HH:MM, 24h)") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    ToggleRow("Water Reminder", reminders.waterEnabled) {
                        reminders = reminders.copy(waterEnabled = it)
                    }
                    if (reminders.waterEnabled) {
                        OutlinedTextField(
                            value = waterIntervalText,
                            onValueChange = {
                                waterIntervalText = it
                                val parsed = it.toIntOrNull()
                                if (parsed != null) {
                                    reminders = reminders.copy(waterIntervalMinutes = parsed)
                                }
                            },
                            label = { Text("Water Interval (minutes, min 15)") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    ToggleRow("Health Survey Reminder", reminders.healthSurveyEnabled) {
                        reminders = reminders.copy(healthSurveyEnabled = it)
                    }
                    if (reminders.healthSurveyEnabled) {
                        OutlinedTextField(
                            value = surveyIntervalText,
                            onValueChange = {
                                surveyIntervalText = it
                                val parsed = it.toIntOrNull()
                                if (parsed != null) {
                                    reminders = reminders.copy(healthSurveyIntervalDays = parsed)
                                }
                            },
                            label = { Text("Survey Interval (days)") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                }
            }

            if (viewModel.errorMessage != null) {
                Text(
                    text = viewModel.errorMessage ?: "",
                    color = Color(0xFF991B1B),
                    fontSize = 13.sp
                )
            }

            if (viewModel.statusMessage != null) {
                Text(
                    text = viewModel.statusMessage ?: "",
                    color = DarkGreen,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Button(
                onClick = { viewModel.saveSettings(context, prefs, reminders) },
                enabled = !viewModel.isLoading,
                colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .height(50.dp)
            ) {
                Text("Save Notification Settings", fontWeight = FontWeight.SemiBold)
            }

            Spacer(modifier = Modifier.height(16.dp))
        }
    }
}

@Composable
private fun ToggleRow(
    label: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(text = label, fontSize = 14.sp, color = DarkGreen)
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}
