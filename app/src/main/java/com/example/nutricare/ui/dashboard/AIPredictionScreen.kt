package com.example.nutricare.ui.dashboard

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.data.remote.MLSinglePredictionDto

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AIPredictionScreen(
    viewModel: PatientCareViewModel,
    onNavigateBack: () -> Unit
) {
    val state by viewModel.uiState.collectAsState()
    val st = state.mlStatus
    val syn = state.mlSyntheticResult

    LaunchedEffect(Unit) {
        viewModel.loadMlStatus()
    }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("AI Predictions", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.loadMlStatus() }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = DarkGreen)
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
            if (state.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen)
            }

            state.errorMessage?.let { err ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                    shape = RoundedCornerShape(14.dp)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text(err, color = MaterialTheme.colorScheme.onErrorContainer, fontSize = 13.sp)
                        TextButton(onClick = { viewModel.loadMlStatus() }) {
                            Text("Retry", color = DarkGreen, fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }

            // Safety Banner
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = Color(0xFFFFF8E1)),
                shape = RoundedCornerShape(14.dp)
            ) {
                Row(
                    modifier = Modifier.padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(Icons.Default.Info, contentDescription = "Safety notice", tint = Color(0xFFF57F17))
                    Spacer(modifier = Modifier.width(10.dp))
                    Text(
                        text = "Research prototype only. Real patient ML predictions are disabled " +
                            "(clinical_use_allowed = false). Outputs below are never medical advice.",
                        fontSize = 12.sp,
                        color = Color(0xFF5D4037),
                        lineHeight = 16.sp
                    )
                }
            }

            // Model Status Card
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = Color.White),
                shape = RoundedCornerShape(16.dp),
                elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
            ) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("ML Service Status", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
                        Surface(
                            color = if (st?.serviceStatus == "healthy") Color(0xFFE8F5E9) else Color(0xFFFFF3E0),
                            shape = RoundedCornerShape(10.dp)
                        ) {
                            Text(
                                text = (st?.serviceStatus ?: "UNKNOWN").uppercase(),
                                color = if (st?.serviceStatus == "healthy") Color(0xFF2E7D32) else Color(0xFFE65100),
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                            )
                        }
                    }
                    if (st != null) {
                        Text(
                            "Loaded Models: ${st.loadedModels}/${st.totalModels} • Total Input Features: ${st.totalInputFeatures}",
                            fontSize = 13.sp,
                            color = Color.DarkGray
                        )
                        Text(
                            "Mode: ${if (st.livePatientMlPredictionsAllowed) "LIVE" else "RESEARCH_ONLY"} • " +
                                "Research Proxy: ${if (st.researchProxyEnabled) "Enabled" else "Safety Gated"}",
                            fontSize = 12.sp,
                            color = Color.Gray
                        )
                    } else {
                        Text("Checking ML service connectivity…", fontSize = 13.sp, color = Color.Gray)
                    }
                    Spacer(modifier = Modifier.height(6.dp))
                    Button(
                        onClick = { viewModel.runSyntheticMlDiagnostic() },
                        enabled = !state.isLoading && (st?.researchProxyEnabled == true),
                        modifier = Modifier.fillMaxWidth(),
                        colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text(
                            text = if (st?.researchProxyEnabled == false)
                                "Synthetic Research Proxy Disabled"
                            else
                                "Run Authorized Synthetic Diagnostic",
                            color = Color.White,
                            fontWeight = FontWeight.Bold
                        )
                    }
                    if (st?.researchProxyEnabled == false) {
                        Text(
                            text = "Enable ALLOW_SYNTHETIC_ML_RESEARCH_PROXY with matching ML research keys to run diagnostics.",
                            fontSize = 11.sp,
                            color = Color(0xFFBF360C)
                        )
                    }
                }
            }

            // Card 1 — Food Preference Prediction
            PredictionModelCard(
                title = "Food Preference Prediction",
                badge = "LightGBM • 28 Features",
                modelLoaded = st?.models?.containsKey("food_recommendation") == true,
                prediction = syn?.foodRecommendation,
                explanation = "Estimates food-ordering preference probability only. Dietary eligibility " +
                    "must be evaluated separately by clinical/allergy rules.",
                missingRequirements = "Real patient dish context (hour_sin, hour_cos, season, dish_name) not yet mapped."
            )

            // Card 2 — Dietary Compliance
            PredictionModelCard(
                title = "Dietary Compliance",
                badge = "LightGBM • 8 Features",
                modelLoaded = st?.models?.containsKey("dietary_compliance") == true,
                prediction = syn?.dietaryCompliance,
                explanation = "Estimates adherence percentage from multi-week rolling compliance history.",
                missingRequirements = "Missing multi-week history: previous_week_compliance, " +
                    "compliance_rolling_3weeks, compliance_rolling_4weeks, compliance_std_4weeks.",
                showComplianceBar = true
            )

            // Card 3 — Health Trend
            PredictionModelCard(
                title = "Health Trend",
                badge = "XGBoost • 14 Features",
                modelLoaded = st?.models?.containsKey("health_trend") == true,
                prediction = syn?.healthTrend,
                explanation = "Doctor review status: PENDING_CLINICAL_VALIDATION. " +
                    "Target-leakage audit warning: model expects 'health_trend' as an input feature.",
                missingRequirements = "Missing quarterly snapshots (previous_quarter_bmi, previous_quarter_compliance) " +
                    "and retraining without target leakage."
            )

            Spacer(modifier = Modifier.height(24.dp))
        }
    }
}

@Composable
private fun PredictionModelCard(
    title: String,
    badge: String,
    modelLoaded: Boolean,
    prediction: MLSinglePredictionDto?,
    explanation: String,
    missingRequirements: String,
    showComplianceBar: Boolean = false
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        shape = RoundedCornerShape(16.dp),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(title, fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
                Surface(color = BadgeBg, shape = RoundedCornerShape(10.dp)) {
                    Text(
                        text = if (modelLoaded) "LOADED" else "CHECK STATUS",
                        color = DarkGreen,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                    )
                }
            }
            Text(badge, fontSize = 12.sp, color = Color.Gray)

            if (prediction != null) {
                Surface(color = Color(0xFFE8F5E9), shape = RoundedCornerShape(10.dp)) {
                    Column(modifier = Modifier.fillMaxWidth().padding(12.dp)) {
                        Text(
                            text = "Synthetic Output: ${prediction.prediction ?: "N/A"}",
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp,
                            color = DarkGreen
                        )
                        if (prediction.interpretation.isNotBlank()) {
                            Text(prediction.interpretation, fontSize = 12.sp, color = Color.DarkGray)
                        }
                        if (showComplianceBar) {
                            val numVal = (prediction.prediction as? Number)?.toFloat()
                            if (numVal != null) {
                                val frac = if (numVal > 1f) (numVal / 100f).coerceIn(0f, 1f) else numVal.coerceIn(0f, 1f)
                                Spacer(modifier = Modifier.height(6.dp))
                                LinearProgressIndicator(
                                    progress = { frac },
                                    modifier = Modifier.fillMaxWidth(),
                                    color = DarkGreen
                                )
                            }
                        }
                    }
                }
            } else {
                Surface(color = Color(0xFFF5F5F5), shape = RoundedCornerShape(10.dp)) {
                    Text(
                        text = "No synthetic diagnostic run yet. Real patient predictions remain disabled.",
                        fontSize = 12.sp,
                        color = Color.DarkGray,
                        modifier = Modifier.fillMaxWidth().padding(10.dp)
                    )
                }
            }

            Text(explanation, fontSize = 12.sp, color = Color.DarkGray, lineHeight = 16.sp)
            Text("Missing for real patients: $missingRequirements", fontSize = 11.sp, color = Color(0xFFBF360C), lineHeight = 15.sp)
        }
    }
}
