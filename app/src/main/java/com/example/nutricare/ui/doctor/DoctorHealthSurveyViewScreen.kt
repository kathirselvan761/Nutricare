package com.example.nutricare.ui.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorHealthSurveyViewScreen(
    viewModel: DoctorPortalViewModel,
    patientId: String?,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(patientId) {
        if (!patientId.isNullOrBlank()) {
            viewModel.loadPatientHealthSurvey(patientId)
        }
    }

    val survey = viewModel.selectedHealthSurvey

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Patient Health Survey", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold) },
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
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp)
        ) {
            Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = RoundedCornerShape(16.dp)) {
                Text(
                    text = "READ-ONLY CLINICAL RECORD",
                    color = MaterialTheme.colorScheme.primary,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(14.dp))

            if (viewModel.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.primary)
                Spacer(modifier = Modifier.height(16.dp))
            }

            viewModel.errorMessage?.let { err ->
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
                Spacer(modifier = Modifier.height(16.dp))
            }

            if (survey != null) {
                FormSectionHeader("Metrics & Demographics")
                FormCard {
                    Column(modifier = Modifier.padding(16.dp)) {
                        SurveyFieldRow("Age", survey.age?.toString() ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow("Gender", survey.gender ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow("Height (cm)", survey.heightCm?.toString() ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow("Weight (kg)", survey.weightKg?.toString() ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow("Waist (cm)", survey.waistCm?.toString() ?: "N/A")
                    }
                }

                Spacer(modifier = Modifier.height(18.dp))

                FormSectionHeader("Conditions & Medications")
                FormCard {
                    Column(modifier = Modifier.padding(16.dp)) {
                        SurveyFieldRow(
                            "Diagnosed Conditions",
                            if (survey.diagnosedConditions.isEmpty()) "None" else survey.diagnosedConditions.joinToString(", ")
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow("Disease Duration", survey.diseaseDuration ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow(
                            "Medications",
                            if (survey.medications.isEmpty()) "None" else survey.medications.joinToString(", ")
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow("Family History", survey.familyHistory ?: "N/A")
                    }
                }

                Spacer(modifier = Modifier.height(18.dp))

                FormSectionHeader("Lifestyle")
                FormCard {
                    Column(modifier = Modifier.padding(16.dp)) {
                        SurveyFieldRow("Activity Level", survey.activityLevel ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        SurveyFieldRow("Smoking Status", survey.smokingStatus ?: "N/A")
                    }
                }
            }

            Spacer(modifier = Modifier.height(32.dp))
        }
    }
}

@Composable
private fun SurveyFieldRow(label: String, value: String) {
    Column {
        Text(text = label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(modifier = Modifier.height(2.dp))
        Text(text = value, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)
    }
}
