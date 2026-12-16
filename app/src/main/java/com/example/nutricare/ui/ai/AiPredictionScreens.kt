package com.example.nutricare.ui.ai

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.model.AiPredictionDomain
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors

@Composable
fun FoodRecommendationScreen(
    viewModel: AiPredictionViewModel,
    onNavigateBack: () -> Unit
) {
    AiPredictionTemplateScreen(
        domain = AiPredictionDomain.FOOD_RECOMMENDATION,
        viewModel = viewModel,
        onNavigateBack = onNavigateBack
    )
}

@Composable
fun DietaryComplianceScreen(
    viewModel: AiPredictionViewModel,
    onNavigateBack: () -> Unit
) {
    AiPredictionTemplateScreen(
        domain = AiPredictionDomain.DIETARY_COMPLIANCE,
        viewModel = viewModel,
        onNavigateBack = onNavigateBack
    )
}

@Composable
fun HealthTrendScreen(
    viewModel: AiPredictionViewModel,
    onNavigateBack: () -> Unit
) {
    AiPredictionTemplateScreen(
        domain = AiPredictionDomain.HEALTH_TREND,
        viewModel = viewModel,
        onNavigateBack = onNavigateBack
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AiPredictionTemplateScreen(
    domain: AiPredictionDomain,
    viewModel: AiPredictionViewModel,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(domain) {
        viewModel.loadSafetyStatus(domain)
        if (domain == AiPredictionDomain.FOOD_RECOMMENDATION) {
            viewModel.loadFoodPredictionHistory()
        }
    }

    val state = viewModel.uiState
    val scrollState = rememberScrollState()
    val semantic = LocalNutriCareSemanticColors.current

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        text = domain.title,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )
                },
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
                    IconButton(
                        onClick = { viewModel.loadSafetyStatus(domain) },
                        enabled = !state.isLoading
                    ) {
                        Icon(
                            imageVector = Icons.Default.Refresh,
                            contentDescription = "Refresh Status",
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
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Research-only & disabled warning banner
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = semantic.warningContainer,
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(
                    modifier = Modifier.padding(16.dp),
                    verticalAlignment = Alignment.Top,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Icon(
                        imageVector = Icons.Default.Warning,
                        contentDescription = null,
                        tint = semantic.onWarningContainer
                    )
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            text = "RESEARCH ONLY • NOT CLINICAL ADVICE",
                            fontSize = 13.sp,
                            fontWeight = FontWeight.Bold,
                            color = semantic.onWarningContainer
                        )
                        Text(
                            text = "LIVE INFERENCE CURRENTLY DISABLED",
                            fontSize = 12.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = semantic.onWarningContainer
                        )
                        Text(
                            text = "Predictions are not clinically approved and cannot be used to prescribe diets or medical treatment.",
                            fontSize = 12.sp,
                            color = semantic.onWarningContainer
                        )
                    }
                }
            }

            if (state.isLoading) {
                FormCard {
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(22.dp),
                            color = MaterialTheme.colorScheme.primary,
                            strokeWidth = 2.dp
                        )
                        Text(
                            text = "Checking AI server safety status...",
                            color = MaterialTheme.colorScheme.onSurface,
                            fontSize = 14.sp
                        )
                    }
                }
            }

            if (state.errorMessage != null) {
                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.errorContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = "Unable to reach AI status service",
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            fontSize = 14.sp
                        )
                        Text(
                            text = state.errorMessage,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            fontSize = 13.sp
                        )
                        OutlinedButton(onClick = { viewModel.loadSafetyStatus(domain) }) {
                            Text("Retry", color = MaterialTheme.colorScheme.onErrorContainer)
                        }
                    }
                }
            }

            FormSectionHeader(title = "Model Contract Summary")
            FormCard {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = domain.description,
                        fontSize = 14.sp,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    Text(
                        text = "Model Identifier: ${domain.modelName}",
                        fontSize = 13.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = "Input Features: ${domain.featureCount}",
                        fontSize = 13.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = "Server Mode: ${state.safetyStatus?.safety?.mode ?: "RESEARCH_ONLY"}",
                        fontSize = 13.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            FormSectionHeader(title = "Prediction Output")
            FormCard {
                if (state.predictionResponse == null) {
                    Row(
                        modifier = Modifier.padding(16.dp),
                        verticalAlignment = Alignment.Top,
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Default.Info,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary
                        )
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text(
                                text = "No predictions available",
                                fontWeight = FontWeight.SemiBold,
                                color = MaterialTheme.colorScheme.onSurface,
                                fontSize = 14.sp
                            )
                            Text(
                                text = state.infoMessage
                                    ?: "Live inference is disabled and output schemas are pending ML team verification.",
                                fontSize = 13.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                } else {
                    val response = state.predictionResponse
                    val foodParsed = response.parsedFoodResult
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (state.isMockResult) {
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = semantic.warningContainer
                            ) {
                                Text(
                                    text = "MOCK DATA • NOT A REAL ML PREDICTION",
                                    color = semantic.onWarningContainer,
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 11.sp,
                                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                                )
                            }
                        }
                        Text(
                            text = "Status: ${response.predictionStatus}",
                            color = MaterialTheme.colorScheme.onSurface,
                            fontWeight = FontWeight.SemiBold
                        )
                        if (domain == AiPredictionDomain.FOOD_RECOMMENDATION && foodParsed != null) {
                            val classText = when (foodParsed.prediction) {
                                1 -> "Class 1: Ordered"
                                0 -> "Class 0: Not ordered"
                                else -> "Unknown class"
                            }
                            Text(
                                text = "Predicted Behaviour: $classText",
                                color = MaterialTheme.colorScheme.primary,
                                fontWeight = FontWeight.Bold,
                                fontSize = 14.sp
                            )
                            foodParsed.orderProbability?.let { prob ->
                                Text(
                                    text = "Uncalibrated Order Score: ${"%.2f".format(prob * 100)}%",
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontSize = 13.sp
                                )
                            }
                            Text(
                                text = "RESEARCH ONLY • NOT A MEDICAL RECOMMENDATION. Predicts food ordering behaviour, not nutritional suitability.",
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                fontSize = 12.sp
                            )
                        }
                    }
                }
            }

            if (domain == AiPredictionDomain.FOOD_RECOMMENDATION) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedButton(
                        onClick = { viewModel.previewMockFoodResult(1) },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Mock Class 1", fontSize = 12.sp)
                    }
                    OutlinedButton(
                        onClick = { viewModel.previewMockFoodResult(0) },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Mock Class 0", fontSize = 12.sp)
                    }
                }

                FormSectionHeader(title = "Prediction History (Research Only)")
                when {
                    state.isHistoryLoading -> {
                        FormCard {
                            Row(
                                modifier = Modifier.fillMaxWidth().padding(16.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(20.dp),
                                    color = MaterialTheme.colorScheme.primary,
                                    strokeWidth = 2.dp
                                )
                                Text(
                                    text = "Loading prediction history...",
                                    color = MaterialTheme.colorScheme.onSurface,
                                    fontSize = 14.sp
                                )
                            }
                        }
                    }

                    state.historyErrorMessage != null -> {
                        Surface(
                            shape = RoundedCornerShape(16.dp),
                            color = MaterialTheme.colorScheme.errorContainer,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Text(
                                    text = "Unable to load prediction history",
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onErrorContainer,
                                    fontSize = 14.sp
                                )
                                Text(
                                    text = state.historyErrorMessage,
                                    color = MaterialTheme.colorScheme.onErrorContainer,
                                    fontSize = 13.sp
                                )
                                OutlinedButton(onClick = { viewModel.loadFoodPredictionHistory() }) {
                                    Text("Retry", color = MaterialTheme.colorScheme.onErrorContainer)
                                }
                            }
                        }
                    }

                    state.historyItems.isEmpty() -> {
                        FormCard {
                            Text(
                                text = "No previous Food Recommendation predictions recorded.",
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                fontSize = 13.sp,
                                modifier = Modifier.padding(16.dp)
                            )
                        }
                    }

                    else -> {
                        state.historyItems.forEach { item ->
                            FormCard {
                                Column(
                                    modifier = Modifier.padding(16.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    val classLabel = when (item.predictedClass) {
                                        1 -> "Class 1: Ordered"
                                        0 -> "Class 0: Not ordered"
                                        else -> "Status: ${item.predictionStatus}"
                                    }
                                    Text(
                                        text = classLabel,
                                        color = MaterialTheme.colorScheme.primary,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 14.sp
                                    )
                                    item.predictionProbability?.let { prob ->
                                        Text(
                                            text = "Uncalibrated Order Score: ${"%.2f".format(prob * 100)}%",
                                            color = MaterialTheme.colorScheme.onSurface,
                                            fontSize = 13.sp
                                        )
                                    }
                                    item.createdAt?.let { ts ->
                                        Text(
                                            text = "Date: $ts",
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            fontSize = 12.sp
                                        )
                                    }
                                    Text(
                                        text = "RESEARCH ONLY • NOT A MEDICAL RECOMMENDATION",
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                }
                            }
                        }

                        if (state.hasMoreHistory) {
                            OutlinedButton(
                                onClick = { viewModel.loadMoreFoodPredictionHistory() },
                                enabled = !state.isLoadingMoreHistory,
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(12.dp)
                            ) {
                                Text(
                                    text = if (state.isLoadingMoreHistory) "Loading more..." else "Load More"
                                )
                            }
                        }
                    }
                }
            }

            Button(
                onClick = { viewModel.attemptPreviewInference(domain) },
                enabled = false,
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                    disabledContainerColor = MaterialTheme.colorScheme.surfaceVariant,
                    disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant
                ),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .height(50.dp)
            ) {
                Text(
                    text = "Live Inference Disabled (Research Only)",
                    fontWeight = FontWeight.SemiBold
                )
            }

            Spacer(modifier = Modifier.height(16.dp))
        }
    }
}
