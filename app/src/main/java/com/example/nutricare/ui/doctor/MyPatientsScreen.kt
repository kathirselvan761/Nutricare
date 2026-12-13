package com.example.nutricare.ui.doctor

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.data.remote.AssignedPatientResponse

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MyPatientsScreen(
    viewModel: DoctorPortalViewModel,
    onPatientClick: (AssignedPatientResponse) -> Unit,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(Unit) {
        viewModel.loadAssignedPatients()
    }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("My Patients", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = DarkGreen
                        )
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.loadAssignedPatients() }) {
                        Icon(imageVector = Icons.Default.Refresh, contentDescription = "Refresh", tint = DarkGreen)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        }
    ) { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (viewModel.isLoading) {
                item {
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen)
                }
            }

            viewModel.errorMessage?.let { err ->
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text(
                            text = err,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            fontSize = 14.sp,
                            modifier = Modifier.padding(14.dp)
                        )
                    }
                }
            }

            if (!viewModel.isLoading && viewModel.assignedPatients.isEmpty()) {
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White)
                    ) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(24.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            Text(
                                text = "No patients are currently assigned to you.",
                                color = Color.DarkGray,
                                fontSize = 14.sp
                            )
                        }
                    }
                }
            } else {
                items(viewModel.assignedPatients, key = { it.patientId }) { patient ->
                    Card(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onPatientClick(patient) },
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White),
                        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = patient.fullName?.ifBlank { "Patient" } ?: "Patient",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 16.sp,
                                    color = DarkGreen
                                )
                                Spacer(modifier = Modifier.height(4.dp))
                                Text(
                                    text = patient.email ?: patient.phoneNumber ?: patient.patientId,
                                    fontSize = 13.sp,
                                    color = Color.DarkGray
                                )
                                Spacer(modifier = Modifier.height(6.dp))
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    SurveyBadge("Health", patient.healthSurveyCompleted)
                                    SurveyBadge("Diet", patient.dietSurveyCompleted)
                                }
                            }
                            Icon(
                                imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                                contentDescription = "View patient",
                                tint = Color.Gray
                            )
                        }
                    }
                }
            }

            item { Spacer(modifier = Modifier.height(24.dp)) }
        }
    }
}

@Composable
private fun SurveyBadge(label: String, completed: Boolean) {
    Surface(
        color = if (completed) Color(0xFFE8F5E9) else Color(0xFFFFF3E0),
        shape = RoundedCornerShape(10.dp)
    ) {
        Text(
            text = "$label: ${if (completed) "Done" else "Pending"}",
            color = if (completed) Color(0xFF2E7D32) else Color(0xFFE65100),
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
        )
    }
}
