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
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.model.AiPredictionDomain
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader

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
    }

    val state = viewModel.uiState
    val scrollState = rememberScrollState()

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        text = domain.title,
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
                actions = {
                    IconButton(
                        onClick = { viewModel.loadSafetyStatus(domain) },
                        enabled = !state.isLoading
                    ) {
                        Icon(
                            imageVector = Icons.Default.Refresh,
                            contentDescription = "Refresh Status",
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
                .verticalScroll(scrollState),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Research-only & disabled warning banner
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = Color(0xFFFFF4E5),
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
                        tint = Color(0xFFB45309)
                    )
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            text = "RESEARCH ONLY • NOT CLINICAL ADVICE",
                            fontSize = 13.sp,
                            fontWeight = FontWeight.Bold,
                            color = Color(0xFF92400E)
                        )
                        Text(
                            text = "LIVE INFERENCE CURRENTLY DISABLED",
                            fontSize = 12.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = Color(0xFFB45309)
                        )
                        Text(
                            text = "Predictions are not clinically approved and cannot be used to prescribe diets or medical treatment.",
                            fontSize = 12.sp,
                            color = Color(0xFF78350F)
                        )
                    }
                }
            }

            if (state.isLoading) {
                FormCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(22.dp),
                            color = DarkGreen,
                            strokeWidth = 2.dp
                        )
                        Text(
                            text = "Checking AI server safety status...",
                            color = DarkGreen,
                            fontSize = 14.sp
                        )
                    }
                }
            }

            if (state.errorMessage != null) {
                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = Color(0xFFFEE2E2),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = "Unable to reach AI status service",
                            fontWeight = FontWeight.Bold,
                            color = Color(0xFF991B1B),
                            fontSize = 14.sp
                        )
                        Text(
                            text = state.errorMessage,
                            color = Color(0xFF7F1D1D),
                            fontSize = 13.sp
                        )
                        OutlinedButton(onClick = { viewModel.loadSafetyStatus(domain) }) {
                            Text("Retry", color = Color(0xFF991B1B))
                        }
                    }
                }
            }

            FormSectionHeader(title = "Model Contract Summary")
            FormCard {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(
                        text = domain.description,
                        fontSize = 14.sp,
                        color = DarkGreen
                    )
                    HorizontalDivider(color = BadgeBg)
                    Text(
                        text = "Model Identifier: ${domain.modelName}",
                        fontSize = 13.sp,
                        color = DarkGreen
                    )
                    Text(
                        text = "Input Features: ${domain.featureCount}",
                        fontSize = 13.sp,
                        color = DarkGreen
                    )
                    Text(
                        text = "Server Mode: ${state.safetyStatus?.safety?.mode ?: "RESEARCH_ONLY"}",
                        fontSize = 13.sp,
                        color = DarkGreen
                    )
                }
            }

            FormSectionHeader(title = "Prediction Output")
            FormCard {
                if (state.predictionResponse == null) {
                    Row(
                        verticalAlignment = Alignment.Top,
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Default.Info,
                            contentDescription = null,
                            tint = DarkGreen
                        )
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text(
                                text = "No predictions available",
                                fontWeight = FontWeight.SemiBold,
                                color = DarkGreen,
                                fontSize = 14.sp
                            )
                            Text(
                                text = state.infoMessage
                                    ?: "Live inference is disabled and output schemas are pending ML team verification.",
                                fontSize = 13.sp,
                                color = Color.DarkGray
                            )
                        }
                    }
                } else {
                    Text(
                        text = "Status: ${state.predictionResponse.predictionStatus}",
                        color = DarkGreen,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }

            Button(
                onClick = { viewModel.attemptPreviewInference(domain) },
                enabled = false,
                colors = ButtonDefaults.buttonColors(
                    containerColor = DarkGreen,
                    disabledContainerColor = Color.LightGray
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
