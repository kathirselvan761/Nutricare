package com.example.nutricare.ui.dashboard

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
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
import com.example.nutricare.data.remote.PatientRecommendationMealResponse
import com.example.nutricare.data.remote.PatientRecommendationResponse
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors

private val MEAL_GROUP_ORDER = listOf(
    "Breakfast",
    "Mid-Morning",
    "Lunch",
    "Evening Snack",
    "Dinner"
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientRecommendationsScreen(
    dashboardViewModel: DashboardViewModel,
    onNavigateBack: () -> Unit
) {
    val selected = dashboardViewModel.selectedRecommendation
    val semantic = LocalNutriCareSemanticColors.current

    LaunchedEffect(Unit) {
        dashboardViewModel.loadRecommendations()
    }

    if (selected != null) {
        BackHandler {
            dashboardViewModel.clearSelectedRecommendation()
        }
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        text = if (selected == null) "My Dietary Recommendations" else "Recommendation Details",
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold,
                        fontSize = 18.sp
                    )
                },
                navigationIcon = {
                    IconButton(
                        onClick = {
                            if (selected != null) {
                                dashboardViewModel.clearSelectedRecommendation()
                            } else {
                                onNavigateBack()
                            }
                        }
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = MaterialTheme.colorScheme.primary
                        )
                    }
                },
                actions = {
                    IconButton(
                        onClick = {
                            if (selected != null) {
                                dashboardViewModel.loadRecommendationDetail(selected.recommendationId)
                            } else {
                                dashboardViewModel.loadRecommendations()
                            }
                        }
                    ) {
                        Icon(
                            imageVector = Icons.Default.Refresh,
                            contentDescription = "Refresh",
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
                .padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            // Clear clinical vs AI research distinction banner
            Surface(
                shape = RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.primaryContainer,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = "DOCTOR-AUTHORED DIETARY PLAN • Read-only clinical guidance authored by your doctor (separate from AI research predictions).",
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.padding(12.dp)
                )
            }

            if (selected == null) {
                // Recommendation List
                if (dashboardViewModel.isRecommendationsLoading) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth(),
                        color = MaterialTheme.colorScheme.primary
                    )
                }

                val err = dashboardViewModel.recommendationsError
                when {
                    err != null -> {
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = MaterialTheme.colorScheme.errorContainer,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(
                                modifier = Modifier.padding(14.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Text(
                                    text = err,
                                    color = MaterialTheme.colorScheme.onErrorContainer,
                                    fontSize = 13.sp
                                )
                                OutlinedButton(onClick = { dashboardViewModel.loadRecommendations() }) {
                                    Text("Retry", color = MaterialTheme.colorScheme.onErrorContainer)
                                }
                            }
                        }
                    }
                    !dashboardViewModel.isRecommendationsLoading && dashboardViewModel.recommendations.isEmpty() -> {
                        FormCard {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    text = "No Dietary Recommendations Yet",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 15.sp,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                                Text(
                                    text = "Your doctor has not submitted a dietary recommendation yet. Check back after your doctor reviews your surveys.",
                                    fontSize = 13.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                    else -> {
                        dashboardViewModel.recommendations.forEach { rec ->
                            PatientRecommendationListCard(
                                recommendation = rec,
                                onClick = {
                                    dashboardViewModel.selectRecommendation(rec)
                                    dashboardViewModel.loadRecommendationDetail(rec.recommendationId)
                                }
                            )
                        }
                    }
                }
            } else {
                // Recommendation Details
                if (dashboardViewModel.isRecommendationDetailLoading) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth(),
                        color = MaterialTheme.colorScheme.primary
                    )
                }

                dashboardViewModel.recommendationDetailError?.let { detailErr ->
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = semantic.warningContainer,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = detailErr,
                            color = semantic.onWarningContainer,
                            fontSize = 12.sp,
                            modifier = Modifier.padding(12.dp)
                        )
                    }
                }

                FormCard {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = selected.title,
                                fontWeight = FontWeight.Bold,
                                fontSize = 18.sp,
                                color = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.weight(1f)
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            RecommendationStatusBadge(status = selected.status)
                        }

                        selected.doctorName?.takeIf { it.isNotBlank() }?.let { docName ->
                            val spec = selected.doctorSpecialization?.takeIf { it.isNotBlank() }
                                ?.let { " ($it)" } ?: ""
                            RecommendationDetailRow("Authoring Doctor", "$docName$spec")
                        }
                        selected.dietaryObjective?.takeIf { it.isNotBlank() }?.let {
                            RecommendationDetailRow("Dietary Objective", it)
                        }
                        selected.summary?.takeIf { it.isNotBlank() }?.let {
                            RecommendationDetailRow("Summary", it)
                        }
                        if (!selected.startDate.isNullOrBlank() || !selected.endDate.isNullOrBlank()) {
                            val dateRange = listOfNotNull(
                                selected.startDate?.takeIf { it.isNotBlank() },
                                selected.endDate?.takeIf { it.isNotBlank() }
                            ).joinToString(" to ")
                            RecommendationDetailRow("Plan Period", dateRange)
                        }
                        selected.submittedAt?.takeIf { it.isNotBlank() }?.let {
                            RecommendationDetailRow("Submitted", it)
                        }
                        selected.doctorComments?.takeIf { it.isNotBlank() }?.let {
                            RecommendationDetailRow("Doctor Comments", it)
                        }
                    }
                }

                FormSectionHeader(title = "Meal Plan (${selected.meals.size})")

                if (selected.meals.isEmpty()) {
                    FormCard {
                        Text(
                            text = "No meal entries listed in this recommendation.",
                            fontSize = 13.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(16.dp)
                        )
                    }
                } else {
                    val grouped = selected.meals
                        .sortedBy { it.sortOrder }
                        .groupBy { it.mealType }
                    val orderedTypes = MEAL_GROUP_ORDER.filter { grouped.containsKey(it) } +
                        grouped.keys.filter { it !in MEAL_GROUP_ORDER }

                    orderedTypes.forEach { mealType ->
                        Text(
                            text = mealType,
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp,
                            color = MaterialTheme.colorScheme.primary
                        )
                        grouped[mealType].orEmpty().forEach { meal ->
                            PatientMealEntryCard(meal = meal)
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(24.dp))
        }
    }
}

@Composable
private fun PatientRecommendationListCard(
    recommendation: PatientRecommendationResponse,
    onClick: () -> Unit
) {
    FormCard {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clickable(onClick = onClick)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = recommendation.title,
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.weight(1f)
                )
                Spacer(modifier = Modifier.width(8.dp))
                RecommendationStatusBadge(status = recommendation.status)
            }

            recommendation.dietaryObjective?.takeIf { it.isNotBlank() }?.let { obj ->
                Text(
                    text = "Objective: $obj",
                    fontSize = 13.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
            }

            if (!recommendation.startDate.isNullOrBlank() || !recommendation.endDate.isNullOrBlank()) {
                val period = listOfNotNull(
                    recommendation.startDate?.takeIf { it.isNotBlank() },
                    recommendation.endDate?.takeIf { it.isNotBlank() }
                ).joinToString(" to ")
                Text(
                    text = "Period: $period",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            recommendation.submittedAt?.takeIf { it.isNotBlank() }?.let { ts ->
                Text(
                    text = "Submitted: $ts",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Text(
                text = "${recommendation.meals.size} meal(s) • Tap to view full plan",
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.primary
            )
        }
    }
}

@Composable
private fun PatientMealEntryCard(meal: PatientRecommendationMealResponse) {
    FormCard {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(
                text = "${meal.mealType}${meal.mealTime?.takeIf { it.isNotBlank() }?.let { " • $it" } ?: ""}",
                fontWeight = FontWeight.Bold,
                fontSize = 12.sp,
                color = MaterialTheme.colorScheme.primary
            )
            Text(
                text = meal.foodName,
                fontWeight = FontWeight.SemiBold,
                fontSize = 15.sp,
                color = MaterialTheme.colorScheme.onSurface
            )
            val qtyStr = buildString {
                meal.quantity?.let { q ->
                    append(if (q % 1.0 == 0.0) q.toInt().toString() else q.toString())
                }
                meal.unit?.takeIf { it.isNotBlank() }?.let { u ->
                    if (isNotEmpty()) append(" ")
                    append(u)
                }
            }
            if (qtyStr.isNotBlank()) {
                Text(
                    text = "Quantity: $qtyStr",
                    fontSize = 13.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            meal.preparationNotes?.takeIf { it.isNotBlank() }?.let { prep ->
                Text(
                    text = "Preparation: $prep",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            meal.additionalNotes?.takeIf { it.isNotBlank() }?.let { notes ->
                Text(
                    text = "Notes: $notes",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun RecommendationStatusBadge(status: String) {
    Surface(
        shape = RoundedCornerShape(8.dp),
        color = MaterialTheme.colorScheme.primaryContainer
    ) {
        Text(
            text = status,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onPrimaryContainer,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
        )
    }
}

@Composable
private fun RecommendationDetailRow(label: String, value: String) {
    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Text(
            text = label,
            fontSize = 12.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}
