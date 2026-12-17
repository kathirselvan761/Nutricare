package com.example.nutricare.ui.admin

import androidx.compose.foundation.clickable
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.AppLogo
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminPatientDetailsScreen(
    patientId: String,
    doctorViewModel: AdminDoctorViewModel,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(patientId) {
        doctorViewModel.loadPatientDetails(patientId)
        doctorViewModel.loadApprovedDoctors()
    }

    val patient = doctorViewModel.selectedPatient
    var selectedDoctorId by remember(patientId, patient?.assignedDoctorId) {
        mutableStateOf(patient?.assignedDoctorId ?: "")
    }
    val scrollState = rememberScrollState()
    val semantic = LocalNutriCareSemanticColors.current

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { AppLogo() },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = MaterialTheme.colorScheme.primary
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
                .verticalScroll(scrollState),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Patient Details & Assignment",
                fontSize = 24.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.primary
            )

            if (doctorViewModel.isLoading && patient == null) {
                Box(modifier = Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
                }
            } else if (patient != null) {
                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surface,
                    shadowElevation = 2.dp,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            text = patient.fullName?.takeIf { it.isNotBlank() } ?: "Patient",
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Text(
                            text = "Email: ${patient.email ?: "N/A"}",
                            fontSize = 13.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = "Phone: ${patient.phoneNumber ?: "Not provided"}",
                            fontSize = 13.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = "Health Survey: ${if (patient.healthSurveyCompleted) "Completed" else "Pending"} • Diet Survey: ${if (patient.dietSurveyCompleted) "Completed" else "Pending"}",
                            fontSize = 13.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                        Text(
                            text = "Current Assigned Doctor: ${patient.assignedDoctorName ?: "Unassigned"}",
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            }

            if (doctorViewModel.assignmentSuccessMessage != null) {
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = semantic.successContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = doctorViewModel.assignmentSuccessMessage ?: "",
                        color = semantic.onSuccessContainer,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 13.sp,
                        modifier = Modifier.padding(14.dp)
                    )
                }
            }

            if (doctorViewModel.errorMessage != null) {
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = MaterialTheme.colorScheme.errorContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = doctorViewModel.errorMessage ?: "",
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        fontSize = 13.sp,
                        modifier = Modifier.padding(14.dp)
                    )
                }
            }

            Text(
                text = "Select Approved Doctor",
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary
            )

            if (doctorViewModel.approvedDoctors.isEmpty()) {
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = MaterialTheme.colorScheme.surface,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "No approved doctors available. Approve a doctor first.",
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        fontSize = 13.sp,
                        modifier = Modifier.padding(16.dp)
                    )
                }
            } else {
                doctorViewModel.approvedDoctors.forEach { doc ->
                    val isSelected = selectedDoctorId == doc.doctorId
                    Surface(
                        shape = RoundedCornerShape(14.dp),
                        color = if (isSelected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface,
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { selectedDoctorId = doc.doctorId }
                    ) {
                        Row(
                            modifier = Modifier.padding(14.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            RadioButton(
                                selected = isSelected,
                                onClick = { selectedDoctorId = doc.doctorId }
                            )
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = doc.fullName ?: "Doctor",
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    fontSize = 14.sp
                                )
                                Text(
                                    text = "${doc.specialization ?: "Specialist"} • ${doc.email}",
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 12.sp
                                )
                            }
                        }
                    }
                }
            }

            Button(
                onClick = {
                    if (selectedDoctorId.isNotBlank()) {
                        doctorViewModel.assignDoctorToPatient(patientId, selectedDoctorId)
                    }
                },
                enabled = selectedDoctorId.isNotBlank() && !doctorViewModel.isAssigning,
                modifier = Modifier.fillMaxWidth().height(50.dp),
                shape = RoundedCornerShape(14.dp)
            ) {
                Text(
                    text = if (doctorViewModel.isAssigning) "Assigning..." else "Assign Doctor to Patient",
                    fontWeight = FontWeight.Bold
                )
            }

            Spacer(modifier = Modifier.height(16.dp))
        }
    }
}
