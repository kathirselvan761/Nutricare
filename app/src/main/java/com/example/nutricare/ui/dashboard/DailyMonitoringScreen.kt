package com.example.nutricare.ui.dashboard

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DailyMonitoringScreen(
    viewModel: PatientCareViewModel,
    onNavigateBack: () -> Unit
) {
    val state by viewModel.uiState.collectAsState()
    var logDate by remember { mutableStateOf("2026-12-17") }
    var waterText by remember { mutableStateOf("2000") }
    var activityText by remember { mutableStateOf("30") }
    var plannedText by remember { mutableStateOf("3") }
    var completedText by remember { mutableStateOf("2") }
    var symptomsNotes by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        viewModel.loadMonitoring()
    }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Daily Dietary Monitoring", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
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
                    text = "DESCRIPTIVE ADHERENCE LOGGING (NON-CLINICAL)",
                    color = DarkGreen,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }
            Spacer(modifier = Modifier.height(12.dp))

            if (state.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen)
                Spacer(modifier = Modifier.height(12.dp))
            }
            state.errorMessage?.let { err ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(err, color = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.padding(12.dp))
                }
                Spacer(modifier = Modifier.height(12.dp))
            }
            state.statusMessage?.let { msg ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = Color(0xFFE8F5E9)),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(msg, color = DarkGreen, modifier = Modifier.padding(12.dp))
                }
                Spacer(modifier = Modifier.height(12.dp))
            }

            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Record Today's Metrics", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
                    Spacer(modifier = Modifier.height(8.dp))
                    OutlinedTextField(
                        value = logDate,
                        onValueChange = { logDate = it },
                        label = { Text("Date (YYYY-MM-DD)") },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = waterText,
                            onValueChange = { waterText = it },
                            label = { Text("Water (ml)") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f)
                        )
                        OutlinedTextField(
                            value = activityText,
                            onValueChange = { activityText = it },
                            label = { Text("Activity (min)") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f)
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = plannedText,
                            onValueChange = { plannedText = it },
                            label = { Text("Planned Meals") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f)
                        )
                        OutlinedTextField(
                            value = completedText,
                            onValueChange = { completedText = it },
                            label = { Text("Completed Meals") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f)
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    OutlinedTextField(
                        value = symptomsNotes,
                        onValueChange = { symptomsNotes = it },
                        label = { Text("General Notes / Symptoms") },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(modifier = Modifier.height(10.dp))
                    Button(
                        onClick = {
                            viewModel.saveMonitoring(
                                logDate = logDate,
                                waterMl = waterText.toIntOrNull() ?: 0,
                                activityMinutes = activityText.toIntOrNull() ?: 0,
                                symptomsNotes = symptomsNotes,
                                plannedCount = plannedText.toIntOrNull() ?: 0,
                                completedCount = completedText.toIntOrNull() ?: 0
                            )
                        },
                        colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Save Daily Monitoring Log")
                    }
                }
            }

            Spacer(modifier = Modifier.height(16.dp))
            Text("Monitoring History (${state.monitoringLogs.size})", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = DarkGreen)
            Spacer(modifier = Modifier.height(8.dp))
            state.monitoringLogs.forEach { entry ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text("Date: ${entry.logDate}", fontWeight = FontWeight.Bold, color = DarkGreen)
                        Text("Water: ${entry.waterIntakeMl} ml • Activity: ${entry.activityMinutes} min", fontSize = 13.sp)
                        entry.mealCompletionRate?.let { rate ->
                            Text("Meal Completion Rate: ${(rate * 100).toInt()}% (Descriptive only)", fontSize = 13.sp, color = DarkGreen)
                        }
                        entry.symptomsNotes?.let { Text("Notes: $it", fontSize = 12.sp, color = Color.Gray) }
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
            }
            Spacer(modifier = Modifier.height(28.dp))
        }
    }
}
