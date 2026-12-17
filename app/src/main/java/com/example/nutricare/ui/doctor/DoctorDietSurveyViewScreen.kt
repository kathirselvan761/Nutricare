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
fun DoctorDietSurveyViewScreen(
    viewModel: DoctorPortalViewModel,
    patientId: String?,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(patientId) {
        if (!patientId.isNullOrBlank()) {
            viewModel.loadPatientDietSurvey(patientId)
        }
    }

    val survey = viewModel.selectedDietSurvey

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Patient Dietary Survey", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold) },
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
                    text = "READ-ONLY DIETARY RECORD",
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
                FormSectionHeader("Preferences & Restrictions")
                FormCard {
                    Column(modifier = Modifier.padding(16.dp)) {
                        DietFieldRow("Food Preference", survey.foodPreference ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        DietFieldRow(
                            "Allergies",
                            if (survey.allergies.isEmpty()) "None" else survey.allergies.joinToString(", ")
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        DietFieldRow(
                            "Dietary Restrictions",
                            if (survey.dietaryRestrictions.isEmpty()) "None" else survey.dietaryRestrictions.joinToString(", ")
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        DietFieldRow("Meals Per Day", survey.mealsPerDay?.toString() ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        DietFieldRow(
                            "Water Intake",
                            survey.waterIntakeMl?.let { "$it ml" } ?: "N/A"
                        )
                    }
                }

                Spacer(modifier = Modifier.height(18.dp))

                FormSectionHeader("Typical Meals")
                FormCard {
                    Column(modifier = Modifier.padding(16.dp)) {
                        DietFieldRow("Breakfast", survey.breakfast?.foods?.joinToString(", ")?.ifBlank { "N/A" } ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        DietFieldRow("Lunch", survey.lunch?.foods?.joinToString(", ")?.ifBlank { "N/A" } ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        DietFieldRow("Dinner", survey.dinner?.foods?.joinToString(", ")?.ifBlank { "N/A" } ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        DietFieldRow("Snacks", survey.snacks?.foods?.joinToString(", ")?.ifBlank { "N/A" } ?: "N/A")
                    }
                }

                if (!survey.foodConsumption.isNullOrEmpty() || !survey.additionalNotes.isNullOrBlank()) {
                    Spacer(modifier = Modifier.height(18.dp))
                    FormSectionHeader("Consumption & Notes")
                    FormCard {
                        Column(modifier = Modifier.padding(16.dp)) {
                            survey.foodConsumption?.forEach { (category, freq) ->
                                DietFieldRow(category, freq)
                                Spacer(modifier = Modifier.height(8.dp))
                            }
                            if (!survey.additionalNotes.isNullOrBlank()) {
                                DietFieldRow("Additional Notes", survey.additionalNotes)
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(32.dp))
        }
    }
}

@Composable
private fun DietFieldRow(label: String, value: String) {
    Column {
        Text(text = label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(modifier = Modifier.height(2.dp))
        Text(text = value, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)
    }
}
