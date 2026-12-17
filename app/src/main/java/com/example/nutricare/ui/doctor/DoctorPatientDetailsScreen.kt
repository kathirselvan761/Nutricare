package com.example.nutricare.ui.doctor

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Favorite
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
import com.example.nutricare.data.remote.DoctorRecommendationResponse
import com.example.nutricare.ui.dashboard.DashboardActionCard
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorPatientDetailsScreen(
    viewModel: DoctorPortalViewModel,
    patientId: String?,
    onViewHealthSurvey: () -> Unit,
    onViewDietSurvey: () -> Unit,
    onCreateRecommendation: () -> Unit,
    onOpenRecommendation: (DoctorRecommendationResponse) -> Unit,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(patientId) {
        if (!patientId.isNullOrBlank()) {
            viewModel.loadPatientDetails(patientId)
        }
    }

    val detail = viewModel.selectedPatientDetail
    val patient = detail?.patient
    val health = detail?.healthSurvey
    val diet = detail?.dietSurvey
    val prefs = viewModel.selectedPatientPreferences
    val semantic = LocalNutriCareSemanticColors.current

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Patient Details", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = MaterialTheme.colorScheme.primary
                        )
                    }
                },
                actions = {
                    if (!patientId.isNullOrBlank()) {
                        IconButton(onClick = { viewModel.loadPatientDetails(patientId) }) {
                            Icon(
                                imageVector = Icons.Default.Refresh,
                                contentDescription = "Refresh",
                                tint = MaterialTheme.colorScheme.primary
                            )
                        }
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
                .padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (viewModel.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.primary)
            }

            viewModel.errorMessage?.let { err ->
                SectionErrorCard(
                    message = err,
                    onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientDetails(patientId) }
                )
            }

            if (patient != null) {
                Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = RoundedCornerShape(16.dp)) {
                    Text(
                        text = "ASSIGNED PATIENT (${patient.assignmentStatus.uppercase()})",
                        color = MaterialTheme.colorScheme.primary,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                    )
                }

                // 1. Patient Overview
                FormSectionHeader(title = "1. Patient Overview")
                val bmiDisplay = if (health?.heightCm != null && health.heightCm > 0 && health.weightKg != null && health.weightKg > 0) {
                    val hM = health.heightCm / 100.0
                    String.format(Locale.US, "%.2f kg/m²", health.weightKg / (hM * hM))
                } else {
                    "Not available"
                }
                FormCard {
                    Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        PatientInfoRow("Patient Name", patient.fullName?.ifBlank { "Patient" } ?: "Patient")
                        PatientInfoRow("Email", patient.email ?: "Not provided")
                        PatientInfoRow("Phone", patient.phoneNumber ?: "Not provided")
                        PatientInfoRow("Age", health?.age?.toString() ?: "Not provided")
                        PatientInfoRow("Gender", health?.gender ?: "Not provided")
                        PatientInfoRow("Height", health?.heightCm?.let { "$it cm" } ?: "Not provided")
                        PatientInfoRow("Weight", health?.weightKg?.let { "$it kg" } ?: "Not provided")
                        PatientInfoRow("BMI", bmiDisplay)
                        PatientInfoRow("Activity Level", health?.activityLevel ?: "Not provided")
                        PatientInfoRow("Fitness Goal", prefs?.fitnessGoal ?: "Not provided")
                    }
                }

                // 2. Health Information
                FormSectionHeader(title = "2. Health Information")
                if (health == null) {
                    EmptySectionCard("No health survey submitted yet.")
                } else {
                    FormCard {
                        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            PatientInfoRow(
                                "Diagnosed Conditions",
                                health.diagnosedConditions.takeIf { it.isNotEmpty() }?.joinToString(", ") ?: "None reported"
                            )
                            PatientInfoRow("Smoking Status", health.smokingStatus ?: "Not provided")
                            PatientInfoRow(
                                "Medications",
                                health.medications.takeIf { it.isNotEmpty() }?.joinToString(", ") ?: "None reported"
                            )
                        }
                    }
                    DashboardActionCard(
                        title = "View Full Health Survey",
                        description = "Inspect complete medical metrics and conditions (read-only).",
                        icon = Icons.Default.Favorite,
                        containerColor = MaterialTheme.colorScheme.surface,
                        onClick = onViewHealthSurvey
                    )
                }

                // 3. Diet Information
                FormSectionHeader(title = "3. Diet Information")
                if (diet == null) {
                    EmptySectionCard("No dietary survey submitted yet.")
                } else {
                    FormCard {
                        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            PatientInfoRow("Food Preference", diet.foodPreference ?: "Not provided")
                            PatientInfoRow(
                                "Dietary Restrictions",
                                diet.dietaryRestrictions.takeIf { it.isNotEmpty() }?.joinToString(", ") ?: "None reported"
                            )
                            PatientInfoRow(
                                "Food Allergies",
                                diet.allergies.takeIf { it.isNotEmpty() }?.joinToString(", ") ?: "None reported"
                            )
                            PatientInfoRow("Meals Per Day", diet.mealsPerDay?.toString() ?: "Not provided")
                            PatientInfoRow("Water Intake", diet.waterIntakeMl?.let { "$it ml" } ?: "Not provided")
                        }
                    }
                    DashboardActionCard(
                        title = "View Full Dietary Survey",
                        description = "Inspect complete meal patterns and consumption frequencies (read-only).",
                        icon = Icons.AutoMirrored.Filled.List,
                        containerColor = MaterialTheme.colorScheme.surface,
                        onClick = onViewDietSurvey
                    )
                }

                // 4. Dietary Preferences
                FormSectionHeader(title = "4. Dietary Preferences")
                when {
                    viewModel.isPreferencesLoading -> SectionLoadingCard("Loading dietary preferences...")
                    viewModel.preferencesError != null -> SectionErrorCard(
                        message = viewModel.preferencesError ?: "Unable to load dietary preferences.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientPreferences(patientId) }
                    )
                    prefs == null -> EmptySectionCard("No dietary preferences recorded.")
                    else -> FormCard {
                        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            PatientInfoRow("Fitness Goal", prefs.fitnessGoal ?: "Not provided")
                            PatientInfoRow(
                                "Cuisine Preferences",
                                prefs.cuisinePreferences?.takeIf { it.isNotEmpty() }?.joinToString(", ") ?: "Not provided"
                            )
                            PatientInfoRow("Dietary Notes", prefs.dietaryNotes ?: "None")
                        }
                    }
                }

                // 5. Food History
                FormSectionHeader(title = "5. Food History")
                when {
                    viewModel.isFoodLogsLoading -> SectionLoadingCard("Loading food logs...")
                    viewModel.foodLogsError != null -> SectionErrorCard(
                        message = viewModel.foodLogsError ?: "Unable to load food logs.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientFoodLogs(patientId) }
                    )
                    viewModel.selectedPatientFoodLogs.isEmpty() -> EmptySectionCard("No food logs recorded.")
                    else -> viewModel.selectedPatientFoodLogs.take(10).forEach { log ->
                        FormCard {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(
                                    text = "${log.foodName} (${log.mealCategory})",
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    fontSize = 14.sp
                                )
                                val qty = if (log.quantityValue != null) "${log.quantityValue} ${log.quantityUnit ?: ""}".trim() else "Quantity N/A"
                                Text(
                                    text = "${log.cuisineType ?: "Cuisine N/A"} • $qty",
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 12.sp
                                )
                                Text(
                                    text = "Logged: ${log.consumedAt}",
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 12.sp
                                )
                            }
                        }
                    }
                }

                // 6. Compliance History
                FormSectionHeader(title = "6. Compliance History")
                when {
                    viewModel.isComplianceLoading -> SectionLoadingCard("Loading compliance history...")
                    viewModel.complianceError != null -> SectionErrorCard(
                        message = viewModel.complianceError ?: "Unable to load compliance history.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientCompliance(patientId) }
                    )
                    viewModel.selectedPatientCompliance.isEmpty() -> EmptySectionCard("No weekly compliance records available.")
                    else -> viewModel.selectedPatientCompliance.take(8).forEach { comp ->
                        FormCard {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(
                                    text = "Year ${comp.isoYear} • Week ${comp.weekOfYear}",
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    fontSize = 14.sp
                                )
                                val rateStr = comp.healthComplianceRate?.let { String.format(Locale.US, "%.1f%%", it * 100.0) } ?: "N/A"
                                Text(
                                    text = "Compliance Rate: $rateStr",
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 13.sp
                                )
                            }
                        }
                    }
                }

                // 7. Health History
                FormSectionHeader(title = "7. Health History")
                when {
                    viewModel.isSnapshotsLoading -> SectionLoadingCard("Loading health snapshots...")
                    viewModel.snapshotsError != null -> SectionErrorCard(
                        message = viewModel.snapshotsError ?: "Unable to load health history.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientHealthSnapshots(patientId) }
                    )
                    viewModel.selectedPatientSnapshots.isEmpty() -> EmptySectionCard("No quarterly health snapshots recorded.")
                    else -> viewModel.selectedPatientSnapshots.take(8).forEach { snap ->
                        FormCard {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(
                                    text = "${snap.snapshotYear} Q${snap.quarter} • BMI: ${String.format(Locale.US, "%.2f", snap.currentBmi)}",
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    fontSize = 14.sp
                                )
                                Text(
                                    text = "Trend: ${snap.healthTrend ?: "N/A"}",
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 13.sp
                                )
                            }
                        }
                    }
                }

                // 8. AI Food Recommendation Research Results (Read-Only, Non-Clinical)
                FormSectionHeader(title = "8. AI Food Recommendation Research Results")
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = semantic.warningContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION. Food Recommendation outputs reflect synthetic ordering behaviour, not nutritional suitability.",
                        color = semantic.onWarningContainer,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(12.dp)
                    )
                }
                when {
                    viewModel.isAiPredictionsLoading -> SectionLoadingCard("Loading AI research records...")
                    viewModel.aiPredictionsError != null -> SectionErrorCard(
                        message = viewModel.aiPredictionsError ?: "Unable to load AI research results.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientAiPredictions(patientId) }
                    )
                    viewModel.selectedPatientAiPredictions.isEmpty() -> EmptySectionCard("No Food Recommendation research predictions recorded.")
                    else -> viewModel.selectedPatientAiPredictions.forEach { pred ->
                        FormCard {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                val classText = when (pred.predictedClass) {
                                    1 -> "Class 1: Ordered"
                                    0 -> "Class 0: Not ordered"
                                    else -> "Status: ${pred.predictionStatus}"
                                }
                                Text(
                                    text = classText,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.primary,
                                    fontSize = 14.sp
                                )
                                pred.predictionProbability?.let { prob ->
                                    Text(
                                        text = "Uncalibrated Order Score: ${String.format(Locale.US, "%.2f%%", prob * 100.0)}",
                                        color = MaterialTheme.colorScheme.onSurface,
                                        fontSize = 13.sp
                                    )
                                }
                                pred.createdAt?.let { ts ->
                                    Text(
                                        text = "Recorded: $ts",
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        fontSize = 12.sp
                                    )
                                }
                                Text(
                                    text = "RESEARCH ONLY • NOT CLINICAL ADVICE",
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                        }
                    }
                }

                // 9. Doctor-Authored Dietary Recommendations (Independent Clinical Plan)
                FormSectionHeader(title = "9. Doctor-Authored Dietary Recommendation")
                Button(
                    onClick = onCreateRecommendation,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text("Create Recommendation", fontWeight = FontWeight.SemiBold)
                }

                when {
                    viewModel.isRecommendationsLoading -> SectionLoadingCard("Loading dietary recommendations...")
                    viewModel.recommendationsError != null -> SectionErrorCard(
                        message = viewModel.recommendationsError ?: "Unable to load dietary recommendations.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientRecommendations(patientId) }
                    )
                    viewModel.selectedPatientRecommendations.isEmpty() -> EmptySectionCard(
                        "No doctor-authored dietary recommendations yet. Create one independently above."
                    )
                    else -> {
                        val drafts = viewModel.selectedPatientRecommendations.filter { it.status == "DRAFT" }
                        val submitted = viewModel.selectedPatientRecommendations.filter { it.status != "DRAFT" }

                        if (drafts.isNotEmpty()) {
                            Text(
                                text = "Drafts (${drafts.size})",
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            drafts.forEach { rec ->
                                RecommendationSummaryCard(
                                    rec = rec,
                                    onClick = { onOpenRecommendation(rec) }
                                )
                            }
                        }

                        if (submitted.isNotEmpty()) {
                            Text(
                                text = "Submitted Recommendations (${submitted.size})",
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            submitted.forEach { rec ->
                                RecommendationSummaryCard(
                                    rec = rec,
                                    onClick = { onOpenRecommendation(rec) }
                                )
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(24.dp))
        }
    }
}

@Composable
private fun RecommendationSummaryCard(
    rec: DoctorRecommendationResponse,
    onClick: () -> Unit
) {
    val isDraft = rec.status == "DRAFT"
    FormCard {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clickable(onClick = onClick)
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = rec.title,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary,
                    fontSize = 15.sp,
                    modifier = Modifier.weight(1f)
                )
                Spacer(modifier = Modifier.width(8.dp))
                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = if (isDraft) {
                        MaterialTheme.colorScheme.secondaryContainer
                    } else {
                        MaterialTheme.colorScheme.primaryContainer
                    }
                ) {
                    Text(
                        text = rec.status,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        color = if (isDraft) {
                            MaterialTheme.colorScheme.onSecondaryContainer
                        } else {
                            MaterialTheme.colorScheme.onPrimaryContainer
                        },
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                    )
                }
            }
            rec.dietaryObjective?.let { obj ->
                Text(
                    text = "Objective: $obj",
                    fontSize = 13.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
            }
            Text(
                text = "${rec.meals.size} meal(s) • ${if (isDraft) "Tap to edit draft" else "Tap to view submitted plan"}",
                fontSize = 12.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            (rec.submittedAt ?: rec.updatedAt ?: rec.createdAt)?.let { ts ->
                Text(
                    text = if (rec.submittedAt != null) "Submitted: $ts" else "Updated: $ts",
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun PatientInfoRow(label: String, value: String) {
    Column {
        Text(text = label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(modifier = Modifier.height(2.dp))
        Text(text = value, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)
    }
}

@Composable
private fun SectionLoadingCard(text: String) {
    FormCard {
        Row(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
            Text(text = text, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun EmptySectionCard(text: String) {
    FormCard {
        Text(
            text = text,
            fontSize = 13.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(14.dp)
        )
    }
}

@Composable
private fun SectionErrorCard(message: String, onRetry: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(12.dp),
        color = MaterialTheme.colorScheme.errorContainer,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(text = message, color = MaterialTheme.colorScheme.onErrorContainer, fontSize = 13.sp)
            OutlinedButton(onClick = onRetry) {
                Text("Retry", color = MaterialTheme.colorScheme.onErrorContainer)
            }
        }
    }
}
