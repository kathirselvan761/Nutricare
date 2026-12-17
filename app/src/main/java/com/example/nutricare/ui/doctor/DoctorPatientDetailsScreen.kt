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
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.data.remote.DoctorRecommendationResponse
import com.example.nutricare.data.remote.NutritionalSuggestionItemResponse
import com.example.nutricare.model.FoodPredictionHistoryItem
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
    onAddSuggestionToPlan: (NutritionalSuggestionItemResponse, String) -> Unit = { _, _ -> },
    onNavigateBack: () -> Unit
) {
    var selectedFoodForDetails by remember { mutableStateOf<NutritionalSuggestionItemResponse?>(null) }
    var selectedAiPredictionForDetails by remember { mutableStateOf<FoodPredictionHistoryItem?>(null) }
    var showDishMenu by remember { mutableStateOf(false) }
    var showCuisineMenu by remember { mutableStateOf(false) }
    var showProfileMenu by remember { mutableStateOf(false) }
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
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            text = "AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION.",
                            color = semantic.onWarningContainer,
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "These predictions describe synthetic food-ordering behaviour only. They do not establish nutritional suitability, medical safety, or dietary appropriateness.",
                            color = semantic.onWarningContainer,
                            fontSize = 12.sp
                        )
                    }
                }
                if (!patientId.isNullOrBlank()) {
                    FormCard {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Text(
                                text = "Run Synthetic Research Prediction",
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurface,
                                fontSize = 15.sp
                            )
                            Text(
                                text = "Uses documented synthetic research profiles and verified candidate dishes only. Real patient survey data is never sent to the ML model.",
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                fontSize = 12.sp
                            )

                            if (viewModel.availableSyntheticProfiles.isNotEmpty()) {
                                val currentProfileLabel = viewModel.availableSyntheticProfiles
                                    .firstOrNull { it.id == viewModel.selectedSyntheticProfileId }
                                    ?.label ?: viewModel.selectedSyntheticProfileId
                                Box {
                                    OutlinedButton(
                                        onClick = { showProfileMenu = true },
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(10.dp)
                                    ) {
                                        Text(
                                            text = "Profile: $currentProfileLabel",
                                            maxLines = 1
                                        )
                                    }
                                    DropdownMenu(
                                        expanded = showProfileMenu,
                                        onDismissRequest = { showProfileMenu = false }
                                    ) {
                                        viewModel.availableSyntheticProfiles.forEach { profile ->
                                            DropdownMenuItem(
                                                text = { Text(profile.label) },
                                                onClick = {
                                                    viewModel.selectSyntheticProfile(profile.id)
                                                    showProfileMenu = false
                                                }
                                            )
                                        }
                                    }
                                }
                            }

                            Box {
                                OutlinedButton(
                                    onClick = { showDishMenu = true },
                                    enabled = viewModel.availableResearchDishes.isNotEmpty(),
                                    modifier = Modifier.fillMaxWidth(),
                                    shape = RoundedCornerShape(10.dp)
                                ) {
                                    Text(
                                        text = if (viewModel.selectedResearchDish.isNotBlank()) {
                                            "Candidate Dish: ${viewModel.selectedResearchDish}"
                                        } else if (viewModel.isResearchCatalogLoading) {
                                            "Loading candidate dishes..."
                                        } else {
                                            "Select Candidate Dish"
                                        }
                                    )
                                }
                                DropdownMenu(
                                    expanded = showDishMenu,
                                    onDismissRequest = { showDishMenu = false }
                                ) {
                                    viewModel.availableResearchDishes.forEach { dish ->
                                        DropdownMenuItem(
                                            text = { Text(dish) },
                                            onClick = {
                                                viewModel.selectResearchDish(dish)
                                                showDishMenu = false
                                            }
                                        )
                                    }
                                }
                            }

                            Box {
                                OutlinedButton(
                                    onClick = { showCuisineMenu = true },
                                    enabled = viewModel.availableResearchCuisines.isNotEmpty(),
                                    modifier = Modifier.fillMaxWidth(),
                                    shape = RoundedCornerShape(10.dp)
                                ) {
                                    Text(
                                        text = if (viewModel.selectedResearchCuisine.isNotBlank()) {
                                            "Cuisine Type: ${viewModel.selectedResearchCuisine}"
                                        } else if (viewModel.isResearchCatalogLoading) {
                                            "Loading cuisine types..."
                                        } else {
                                            "Select Cuisine Type"
                                        }
                                    )
                                }
                                DropdownMenu(
                                    expanded = showCuisineMenu,
                                    onDismissRequest = { showCuisineMenu = false }
                                ) {
                                    viewModel.availableResearchCuisines.forEach { cuisine ->
                                        DropdownMenuItem(
                                            text = { Text(cuisine) },
                                            onClick = {
                                                viewModel.selectResearchCuisine(cuisine)
                                                showCuisineMenu = false
                                            }
                                        )
                                    }
                                }
                            }

                            viewModel.syntheticPredictionError?.let { err ->
                                Text(
                                    text = err,
                                    color = MaterialTheme.colorScheme.error,
                                    fontSize = 12.sp
                                )
                            }

                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Button(
                                    onClick = { viewModel.runSyntheticFoodPrediction(patientId) },
                                    enabled = !viewModel.isRunningSyntheticPrediction &&
                                        viewModel.selectedResearchDish.isNotBlank() &&
                                        viewModel.selectedResearchCuisine.isNotBlank(),
                                    modifier = Modifier.weight(1f),
                                    shape = RoundedCornerShape(10.dp)
                                ) {
                                    if (viewModel.isRunningSyntheticPrediction) {
                                        CircularProgressIndicator(
                                            modifier = Modifier.size(16.dp),
                                            strokeWidth = 2.dp,
                                            color = MaterialTheme.colorScheme.onPrimary
                                        )
                                        Spacer(modifier = Modifier.width(8.dp))
                                    }
                                    Text("Run Prediction", fontWeight = FontWeight.SemiBold)
                                }
                                OutlinedButton(
                                    onClick = { viewModel.loadPatientAiPredictions(patientId) },
                                    enabled = !viewModel.isAiPredictionsLoading,
                                    shape = RoundedCornerShape(10.dp)
                                ) {
                                    Text("Refresh AI Results")
                                }
                            }

                            viewModel.latestSyntheticPrediction?.let { latest ->
                                HorizontalDivider()
                                Text(
                                    text = "Latest Prediction: ${latest.dishName} (${latest.cuisineType})",
                                    fontWeight = FontWeight.SemiBold,
                                    fontSize = 13.sp,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                                Text(
                                    text = if (latest.predictedClass == 1) {
                                        "Class 1: ORDERED (${String.format(Locale.US, "%.2f%%", latest.predictionProbability * 100.0)})"
                                    } else {
                                        "Class 0: NOT ORDERED (${String.format(Locale.US, "%.2f%%", latest.predictionProbability * 100.0)})"
                                    },
                                    color = MaterialTheme.colorScheme.primary,
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 13.sp
                                )
                            }
                        }
                    }
                }

                Text(
                    text = "Research Prediction History",
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 14.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                when {
                    viewModel.isAiPredictionsLoading -> SectionLoadingCard("Loading AI research records...")
                    viewModel.aiPredictionsError != null -> SectionErrorCard(
                        message = viewModel.aiPredictionsError ?: "Unable to load AI research results.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.loadPatientAiPredictions(patientId) }
                    )
                    viewModel.selectedPatientAiPredictions.isEmpty() -> FormCard {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text(
                                text = "No synthetic research predictions recorded yet.",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                            Text(
                                text = "Select a candidate dish and cuisine above, then tap 'Run Prediction' to execute the Food Recommendation research model.",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                    else -> viewModel.selectedPatientAiPredictions.forEach { pred ->
                        FormCard {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                pred.dishName?.takeIf { it.isNotBlank() }?.let { dish ->
                                    Text(
                                        text = "Candidate Dish: $dish",
                                        fontWeight = FontWeight.Bold,
                                        color = MaterialTheme.colorScheme.onSurface,
                                        fontSize = 15.sp
                                    )
                                }
                                pred.cuisineType?.takeIf { it.isNotBlank() }?.let { cuisine ->
                                    Text(
                                        text = "Cuisine Type: $cuisine",
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        fontSize = 13.sp
                                    )
                                }
                                val classText = when (pred.predictedClass) {
                                    1 -> "Class 1: ORDERED – Predicted synthetic ordering behaviour."
                                    0 -> "Class 0: NOT ORDERED – Predicted synthetic ordering behaviour."
                                    else -> "Status: ${pred.predictionStatus}"
                                }
                                Text(
                                    text = classText,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.primary,
                                    fontSize = 14.sp
                                )
                                Text(
                                    text = pred.interpretation,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 12.sp
                                )
                                pred.predictionProbability?.let { prob ->
                                    Text(
                                        text = "Uncalibrated probability: ${String.format(Locale.US, "%.2f%%", prob * 100.0)}",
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
                                TextButton(
                                    onClick = { selectedAiPredictionForDetails = pred },
                                    contentPadding = PaddingValues(0.dp)
                                ) {
                                    Text("View Prediction Details")
                                }
                            }
                        }
                    }
                }

                // 8B. Nutritional Recommendation Engine Suggestions (Independent of ML Models)
                FormSectionHeader(title = "8B. Nutritional Recommendation Engine")
                val analysis = viewModel.selectedPatientNutritionalAnalysis
                if (!patientId.isNullOrBlank()) {
                    FilledTonalButton(
                        onClick = { viewModel.refreshPatientNutritionalAnalysis(patientId) },
                        enabled = !viewModel.isNutritionalAnalysisLoading,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text(
                            if (analysis == null) "Run Nutritional Analysis" else "Refresh Analysis",
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }
                when {
                    viewModel.isNutritionalAnalysisLoading -> SectionLoadingCard("Analyzing patient nutritional profile...")
                    viewModel.nutritionalAnalysisError != null -> SectionErrorCard(
                        message = viewModel.nutritionalAnalysisError ?: "Unable to load nutritional analysis.",
                        onRetry = { if (!patientId.isNullOrBlank()) viewModel.refreshPatientNutritionalAnalysis(patientId) }
                    )
                    analysis == null -> EmptySectionCard(
                        "No nutritional engine analysis generated yet. Tap 'Run Nutritional Analysis' above."
                    )
                    else -> {
                        FormCard {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                PatientInfoRow("Engine Version", analysis.engineVersion)
                                PatientInfoRow("Data Completeness", analysis.dataCompleteness.uppercase())
                                PatientInfoRow("Review Status", analysis.overallReviewStatus.replace("_", " ").uppercase())
                                analysis.bmi?.let { b ->
                                    PatientInfoRow("Analyzed BMI", String.format(Locale.US, "%.2f", b))
                                }
                                if (analysis.missingFields.isNotEmpty()) {
                                    Text(
                                        text = "Missing Fields: ${analysis.missingFields.joinToString(", ")}",
                                        color = semantic.onWarningContainer,
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                }
                                if (analysis.excludedCategories.isNotEmpty()) {
                                    Text(
                                        text = "Filtered Out: ${analysis.excludedCategories.joinToString(" • ")}",
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        fontSize = 12.sp
                                    )
                                }
                                analysis.createdAt?.let { ts ->
                                    Text(
                                        text = "Generated: $ts",
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        fontSize = 11.sp
                                    )
                                }
                            }
                        }

                        analysis.mealGroups.forEach { group ->
                            Text(
                                text = group.mealCategory,
                                fontWeight = FontWeight.Bold,
                                fontSize = 14.sp,
                                color = MaterialTheme.colorScheme.primary
                            )
                            if (group.items.isEmpty()) {
                                EmptySectionCard(group.emptyMessage ?: "No verified ${group.mealCategory} suggestions.")
                            } else {
                                group.items.forEach { item ->
                                    FormCard {
                                        Column(
                                            modifier = Modifier.padding(14.dp),
                                            verticalArrangement = Arrangement.spacedBy(6.dp)
                                        ) {
                                            Text(
                                                text = item.foodName,
                                                fontWeight = FontWeight.Bold,
                                                fontSize = 15.sp,
                                                color = MaterialTheme.colorScheme.onSurface
                                            )
                                            Text(
                                                text = "${item.servingSize} • ${item.calories.toInt()} kcal • P:${item.proteinG}g C:${item.carbsG}g F:${item.fatG}g Fibre:${item.fibreG}g",
                                                fontSize = 12.sp,
                                                color = MaterialTheme.colorScheme.primary,
                                                fontWeight = FontWeight.SemiBold
                                            )
                                            Text(
                                                text = item.explanation,
                                                fontSize = 12.sp,
                                                color = MaterialTheme.colorScheme.onSurface
                                            )
                                            item.limitations?.let { lim ->
                                                Text(
                                                    text = "Limitation: $lim",
                                                    fontSize = 11.sp,
                                                    color = semantic.onWarningContainer
                                                )
                                            }
                                            Text(
                                                text = "Source: ${item.dataSource} • Status: ${item.reviewStatus.replace("_", " ")}",
                                                fontSize = 11.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                            Row(
                                                modifier = Modifier.fillMaxWidth(),
                                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                                            ) {
                                                OutlinedButton(
                                                    onClick = { selectedFoodForDetails = item },
                                                    modifier = Modifier.weight(1f)
                                                ) {
                                                    Text("View Food Details", fontSize = 12.sp)
                                                }
                                                Button(
                                                    onClick = { onAddSuggestionToPlan(item, analysis.analysisId) },
                                                    modifier = Modifier.weight(1f)
                                                ) {
                                                    Text("Add to Dietary Plan", fontSize = 12.sp)
                                                }
                                            }
                                        }
                                    }
                                }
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

    selectedFoodForDetails?.let { food ->
        AlertDialog(
            onDismissRequest = { selectedFoodForDetails = null },
            title = { Text(food.foodName, fontWeight = FontWeight.Bold) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Code: ${food.foodCode} • Cuisine: ${food.cuisine}", fontSize = 12.sp)
                    Text("Serving: ${food.servingSize}", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                    Text(
                        "Calories: ${food.calories.toInt()} kcal | Protein: ${food.proteinG} g | Carbs: ${food.carbsG} g | Fat: ${food.fatG} g | Fibre: ${food.fibreG} g",
                        fontSize = 12.sp
                    )
                    food.sugarMgOrNullDisplay(food.sugarG, food.sodiumMg)?.let {
                        Text(it, fontSize = 12.sp)
                    }
                    Text("Dietary Category: ${food.dietaryCategory}", fontSize = 12.sp)
                    Text("Ingredients: ${food.ingredients.joinToString(", ")}", fontSize = 12.sp)
                    Text("Allergens: ${food.allergens.joinToString(", ")}", fontSize = 12.sp)
                    Text("Source: ${food.dataSource} (${food.sourceReference})", fontSize = 11.sp)
                }
            },
            confirmButton = {
                TextButton(onClick = { selectedFoodForDetails = null }) {
                    Text("Close")
                }
            }
        )
    }

    selectedAiPredictionForDetails?.let { pred ->
        AlertDialog(
            onDismissRequest = { selectedAiPredictionForDetails = null },
            title = {
                Text(
                    text = pred.dishName ?: "Synthetic Food Prediction",
                    fontWeight = FontWeight.Bold
                )
            },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Prediction ID: ${pred.predictionId}", fontSize = 11.sp)
                    pred.cuisineType?.let { Text("Cuisine Type: $it", fontSize = 13.sp) }
                    Text(
                        text = when (pred.predictedClass) {
                            1 -> "Predicted Class: 1 (ORDERED)"
                            0 -> "Predicted Class: 0 (NOT ORDERED)"
                            else -> "Status: ${pred.predictionStatus}"
                        },
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.primary
                    )
                    pred.predictionProbability?.let { prob ->
                        Text(
                            "Uncalibrated Order Probability: ${String.format(Locale.US, "%.2f%%", prob * 100.0)}",
                            fontSize = 13.sp
                        )
                    }
                    Text("Interpretation: ${pred.interpretation}", fontSize = 12.sp)
                    pred.createdAt?.let { Text("Recorded: $it", fontSize = 11.sp) }
                    Text(
                        text = "AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION. These predictions describe synthetic food-ordering behaviour only.",
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = semantic.onWarningContainer
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = { selectedAiPredictionForDetails = null }) {
                    Text("Close")
                }
            }
        )
    }
}

private fun NutritionalSuggestionItemResponse.sugarMgOrNullDisplay(
    sugar: Double?,
    sodium: Double?
): String? {
    val parts = mutableListOf<String>()
    sugar?.let { parts.add("Sugar: $it g") }
    sodium?.let { parts.add("Sodium: $it mg") }
    return parts.takeIf { it.isNotEmpty() }?.joinToString(" | ")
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
