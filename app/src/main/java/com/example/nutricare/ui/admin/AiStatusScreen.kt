package com.example.nutricare.ui.admin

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
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.model.AiModelInfo
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AiStatusScreen(
    viewModel: AiStatusViewModel,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(Unit) {
        viewModel.fetchStatus()
    }

    val statusData = viewModel.aiStatus
    val scrollState = rememberScrollState()

    val serverAvailable = statusData?.aiServer?.available == true
    val overall = statusData?.overallStatus?.uppercase() ?: if (viewModel.errorMessage != null) "UNAVAILABLE" else "CHECKING"

    val safety = statusData?.safety
    val safetyModeText = if (safety?.mode == "RESEARCH_ONLY" || safety?.clinicalUseAllowed != true) {
        "RESEARCH ONLY"
    } else {
        safety.mode ?: "RESEARCH ONLY"
    }
    val deploymentText = if (safety?.clinicalDeployment == "NOT APPROVED" || safety?.clinicalUseAllowed != true) {
        "CLINICAL DEPLOYMENT NOT APPROVED"
    } else {
        safety.clinicalDeployment ?: "CLINICAL DEPLOYMENT NOT APPROVED"
    }
    val predictionsText = if (safety?.patientPredictionsEnabled == true) {
        "PATIENT PREDICTIONS ENABLED"
    } else {
        "PATIENT PREDICTIONS DISABLED"
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("AI Model Status", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold) },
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
                        onClick = { viewModel.refreshStatus() },
                        enabled = !viewModel.isLoading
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
                .verticalScroll(scrollState)
                .padding(horizontal = 20.dp)
        ) {
            Spacer(modifier = Modifier.height(6.dp))

            Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = RoundedCornerShape(16.dp)) {
                Text(
                    text = "ML SYSTEM MONITORING",
                    color = MaterialTheme.colorScheme.primary,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(10.dp))

            Text(
                text = "NutriCare AI Model Status",
                fontSize = 26.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.primary
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Last Checked: ${viewModel.lastCheckedAt ?: "Not checked yet"}",
                fontSize = 12.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Spacer(modifier = Modifier.height(16.dp))

            if (viewModel.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.primary)
                Spacer(modifier = Modifier.height(16.dp))
            }

            // Mandatory Research-Only / Clinical Safety Banner
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = LocalNutriCareSemanticColors.current.warningContainer)
            ) {
                Row(
                    modifier = Modifier.padding(14.dp),
                    verticalAlignment = Alignment.Top
                ) {
                    Icon(
                        imageVector = Icons.Default.Warning,
                        contentDescription = "Safety Notice",
                        tint = LocalNutriCareSemanticColors.current.onWarningContainer,
                        modifier = Modifier.size(22.dp)
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Column {
                        Text(
                            text = safetyModeText,
                            fontWeight = FontWeight.ExtraBold,
                            fontSize = 13.sp,
                            color = LocalNutriCareSemanticColors.current.onWarningContainer
                        )
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(
                            text = deploymentText,
                            fontWeight = FontWeight.Bold,
                            fontSize = 12.sp,
                            color = LocalNutriCareSemanticColors.current.onWarningContainer
                        )
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(
                            text = predictionsText,
                            fontWeight = FontWeight.Bold,
                            fontSize = 12.sp,
                            color = LocalNutriCareSemanticColors.current.onWarningContainer
                        )
                        safety?.message?.let { msg ->
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = msg,
                                fontSize = 12.sp,
                                color = LocalNutriCareSemanticColors.current.onWarningContainer,
                                lineHeight = 16.sp
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(16.dp))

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

            // 1. AI Server Status
            FormSectionHeader(title = "1. AI Server Status")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "ML Server",
                            fontWeight = FontWeight.Bold,
                            fontSize = 16.sp,
                            color = MaterialTheme.colorScheme.primary
                        )
                        StatusPill(
                            text = if (serverAvailable) "ONLINE" else "OFFLINE / UNAVAILABLE",
                            isPositive = serverAvailable
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Overall Status: $overall",
                        fontSize = 13.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    statusData?.aiServer?.let { server ->
                        if (server.loadedModels != null && server.totalModels != null) {
                            Spacer(modifier = Modifier.height(4.dp))
                            Text(
                                text = "Loaded Models: ${server.loadedModels} / ${server.totalModels}",
                                fontSize = 13.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(18.dp))

            // 2-4. Individual ML Model Statuses
            FormSectionHeader(title = "2. ML Model Statuses")
            ModelStatusCard(
                title = "Food Recommendation Model",
                info = statusData?.models?.get("food_recommendation")
            )
            Spacer(modifier = Modifier.height(10.dp))
            ModelStatusCard(
                title = "Dietary Compliance Model",
                info = statusData?.models?.get("dietary_compliance")
            )
            Spacer(modifier = Modifier.height(10.dp))
            ModelStatusCard(
                title = "Health Trend Model",
                info = statusData?.models?.get("health_trend")
            )

            Spacer(modifier = Modifier.height(18.dp))

            // 5-7. Clinical Safety, Deployment & Prediction Availability
            FormSectionHeader(title = "3. Clinical Safety & Governance")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    SafetyDetailRow("Clinical Safety Status", safetyModeText)
                    Spacer(modifier = Modifier.height(10.dp))
                    SafetyDetailRow("Clinical Deployment Status", deploymentText)
                    Spacer(modifier = Modifier.height(10.dp))
                    SafetyDetailRow("Patient Prediction Availability", predictionsText)
                    Spacer(modifier = Modifier.height(10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = Icons.Default.Info,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(16.dp)
                        )
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(
                            text = "Clinical Use Allowed: ${if (safety?.clinicalUseAllowed == true) "Yes" else "No"}",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(24.dp))

            Button(
                onClick = { viewModel.refreshStatus() },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(54.dp),
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary, contentColor = MaterialTheme.colorScheme.onPrimary),
                shape = RoundedCornerShape(27.dp),
                enabled = !viewModel.isLoading
            ) {
                Icon(
                    imageVector = Icons.Default.Refresh,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimary
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = if (viewModel.isLoading) "Refreshing..." else "Refresh Status",
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onPrimary
                )
            }

            Spacer(modifier = Modifier.height(32.dp))
        }
    }
}

@Composable
private fun ModelStatusCard(title: String, info: AiModelInfo?) {
    val rawStatus = info?.status ?: "UNAVAILABLE"
    val isLoaded = rawStatus.equals("LOADED", ignoreCase = true)

    FormCard {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    fontWeight = FontWeight.Bold,
                    fontSize = 15.sp,
                    color = MaterialTheme.colorScheme.primary
                )
                StatusPill(text = rawStatus.uppercase(), isPositive = isLoaded)
            }
            if (info != null) {
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    text = "Algorithm: ${info.algorithm ?: "N/A"} • Task: ${info.task ?: "N/A"} • Features: ${info.featureCount ?: 0}",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun StatusPill(text: String, isPositive: Boolean) {
    Surface(
        color = if (isPositive) LocalNutriCareSemanticColors.current.successContainer else MaterialTheme.colorScheme.errorContainer,
        shape = RoundedCornerShape(10.dp)
    ) {
        Text(
            text = text,
            color = if (isPositive) LocalNutriCareSemanticColors.current.onSuccessContainer else MaterialTheme.colorScheme.onErrorContainer,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
        )
    }
}

@Composable
private fun SafetyDetailRow(label: String, value: String) {
    Column {
        Text(text = label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(modifier = Modifier.height(2.dp))
        Text(text = value, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
    }
}
