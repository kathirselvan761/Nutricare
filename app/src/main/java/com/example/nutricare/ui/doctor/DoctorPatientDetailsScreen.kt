package com.example.nutricare.ui.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.List
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.ui.dashboard.DashboardActionCard
import com.example.nutricare.ui.healthsurvey.FormCard

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorPatientDetailsScreen(
    viewModel: DoctorPortalViewModel,
    patientId: String?,
    onViewHealthSurvey: () -> Unit,
    onViewDietSurvey: () -> Unit,
    onViewFoodHistory: () -> Unit,
    onOpenReviewQueue: () -> Unit = {},
    onOpenAiPredictions: () -> Unit = {},
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(patientId) {
        if (!patientId.isNullOrBlank()) {
            viewModel.loadPatientDetails(patientId)
            viewModel.loadPatientFoodAnalysis(patientId)
            viewModel.loadReviewQueue()
        }
    }

    var foodSearchQuery by remember { mutableStateOf("") }
    var notesInput by remember { mutableStateOf("Educational plan verified for assigned patient discussion.") }
    var modificationsInput by remember { mutableStateOf("") }

    val detail = viewModel.selectedPatientDetail
    val patient = detail?.patient

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Patient Details", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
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
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp)
        ) {
            if (viewModel.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen)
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

            if (patient != null) {
                Surface(color = BadgeBg, shape = RoundedCornerShape(16.dp)) {
                    Text(
                        text = "ASSIGNED PATIENT (${patient.assignmentStatus.uppercase()})",
                        color = DarkGreen,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                    )
                }

                Spacer(modifier = Modifier.height(12.dp))

                Text(
                    text = patient.fullName?.ifBlank { "Patient" } ?: "Patient",
                    fontSize = 26.sp,
                    fontWeight = FontWeight.ExtraBold,
                    color = DarkGreen
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = patient.email ?: patient.phoneNumber ?: patient.patientId,
                    fontSize = 14.sp,
                    color = Color.DarkGray
                )

                Spacer(modifier = Modifier.height(18.dp))

                FormCard {
                    Column(modifier = Modifier.padding(16.dp)) {
                        PatientInfoRow("Patient ID", patient.patientId)
                        Spacer(modifier = Modifier.height(10.dp))
                        PatientInfoRow("Email", patient.email ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        PatientInfoRow("Phone", patient.phoneNumber ?: "N/A")
                        Spacer(modifier = Modifier.height(10.dp))
                        PatientInfoRow(
                            "Health Survey",
                            if (patient.healthSurveyCompleted) "Completed" else "Pending"
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        PatientInfoRow(
                            "Dietary Survey",
                            if (patient.dietSurveyCompleted) "Completed" else "Pending"
                        )
                    }
                }

                Spacer(modifier = Modifier.height(20.dp))

                DashboardActionCard(
                    title = "View Health Survey",
                    description = if (patient.healthSurveyCompleted)
                        "Inspect patient's medical metrics, conditions, and medications (read-only)."
                    else
                        "No health survey submitted yet.",
                    icon = Icons.Default.Favorite,
                    containerColor = Color.White,
                    onClick = onViewHealthSurvey
                )

                Spacer(modifier = Modifier.height(12.dp))

                DashboardActionCard(
                    title = "View Dietary Survey",
                    description = if (patient.dietSurveyCompleted)
                        "Inspect patient's food preferences, allergies, and meal patterns (read-only)."
                    else
                        "No dietary survey submitted yet.",
                    icon = Icons.Default.List,
                    containerColor = Color.White,
                    onClick = onViewDietSurvey
                )

                Spacer(modifier = Modifier.height(12.dp))

                DashboardActionCard(
                    title = "View Food Analysis History",
                    description = "Inspect patient's logged foods, AI action evaluations, and review context.",
                    icon = Icons.Default.List,
                    containerColor = Color.White,
                    onClick = onViewFoodHistory
                )

                Spacer(modifier = Modifier.height(12.dp))

                DashboardActionCard(
                    title = "Review & Approve Recommendations",
                    description = "Open the Clinician Review Queue to view, edit notes, approve, modify, or reject educational nutrition evaluations.",
                    icon = Icons.Default.List,
                    containerColor = Color.White,
                    onClick = onOpenReviewQueue
                )

                Spacer(modifier = Modifier.height(16.dp))

                // Search & Preview Food Recommendation Model Output + Direct Approve / Edit
                val foodData = viewModel.selectedPatientFoodAnalysis
                val allActions = foodData?.analyses?.flatMap { it.actions } ?: emptyList()
                val query = foodSearchQuery.trim()
                val filteredActions = if (query.isBlank()) {
                    allActions
                } else {
                    allActions.filter { act ->
                        act.foodName.contains(query, ignoreCase = true) ||
                            act.recommendedAction.contains(query, ignoreCase = true) ||
                            act.reviewStatus.contains(query, ignoreCase = true) ||
                            (act.reason?.contains(query, ignoreCase = true) == true)
                    }
                }
                val patientPendingTicket = viewModel.reviewQueue.firstOrNull {
                    it.patientId == patient.patientId && it.decision == null
                }

                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(
                            text = "Food Recommendation Preview & Review",
                            fontWeight = FontWeight.Bold,
                            fontSize = 16.sp,
                            color = DarkGreen
                        )
                        Spacer(modifier = Modifier.height(6.dp))
                        Button(
                            onClick = { viewModel.generateRecommendationForPatient(patient.patientId) },
                            enabled = !viewModel.isLoading && patient.healthSurveyCompleted && patient.dietSurveyCompleted,
                            colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = "Run Food Recommendation Model",
                                color = Color.White,
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.sp
                            )
                        }
                        if (!patient.healthSurveyCompleted || !patient.dietSurveyCompleted) {
                            Spacer(modifier = Modifier.height(4.dp))
                            Text(
                                text = "Patient must complete both Health and Dietary surveys before running the model.",
                                fontSize = 11.sp,
                                color = Color(0xFFE65100)
                            )
                        }
                        Spacer(modifier = Modifier.height(10.dp))
                        OutlinedTextField(
                            value = foodSearchQuery,
                            onValueChange = { foodSearchQuery = it },
                            placeholder = { Text("Search food recommendation (e.g. idli, rice)...") },
                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = "Search", tint = DarkGreen) },
                            trailingIcon = {
                                if (foodSearchQuery.isNotEmpty()) {
                                    IconButton(onClick = { foodSearchQuery = "" }) {
                                        Icon(Icons.Default.Close, contentDescription = "Clear", tint = Color.Gray)
                                    }
                                }
                            },
                            singleLine = true,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth()
                        )
                        Spacer(modifier = Modifier.height(10.dp))

                        if (filteredActions.isEmpty()) {
                            Text(
                                text = if (allActions.isEmpty())
                                    "No food recommendation outputs recorded for this patient yet."
                                else
                                    "No food recommendations match \"$query\".",
                                fontSize = 13.sp,
                                color = Color.Gray
                            )
                        } else {
                            Text(
                                text = "Showing ${filteredActions.size} of ${allActions.size} recommendation(s):",
                                fontSize = 12.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = DarkGreen
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            filteredActions.take(8).forEach { act ->
                                Surface(
                                    color = Color(0xFFF1F8E9),
                                    shape = RoundedCornerShape(10.dp),
                                    modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)
                                ) {
                                    Column(modifier = Modifier.padding(10.dp)) {
                                        Text(
                                            text = "${act.foodName} — ${act.recommendedAction}",
                                            fontWeight = FontWeight.Bold,
                                            fontSize = 13.sp,
                                            color = DarkGreen
                                        )
                                        Text(
                                            text = "Status: ${act.reviewStatus}",
                                            fontSize = 11.sp,
                                            color = Color(0xFF1B5E20)
                                        )
                                        act.reason?.takeIf { it.isNotBlank() }?.let { r ->
                                            Text(text = r, fontSize = 11.5.sp, color = Color.DarkGray)
                                        }
                                    }
                                }
                            }
                        }

                        if (patientPendingTicket != null) {
                            Spacer(modifier = Modifier.height(12.dp))
                            HorizontalDivider(color = Color(0xFFE0E5E1))
                            Spacer(modifier = Modifier.height(10.dp))
                            Text(
                                text = "Pending Ticket ${patientPendingTicket.id.take(8)} — Approve or Edit",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.sp,
                                color = DarkGreen
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            OutlinedTextField(
                                value = notesInput,
                                onValueChange = { notesInput = it },
                                label = { Text("Clinical Review Notes") },
                                modifier = Modifier.fillMaxWidth()
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            OutlinedTextField(
                                value = modificationsInput,
                                onValueChange = { modificationsInput = it },
                                label = { Text("Edited Food Modifications (comma-separated)") },
                                placeholder = { Text("e.g. Replace white rice with brown rice") },
                                modifier = Modifier.fillMaxWidth()
                            )
                            Spacer(modifier = Modifier.height(8.dp))
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Button(
                                    onClick = {
                                        viewModel.submitReviewDecision(patientPendingTicket.id, "approve", notesInput)
                                    },
                                    colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                                    modifier = Modifier.weight(1f)
                                ) { Text("Approve", fontSize = 12.sp) }
                                OutlinedButton(
                                    onClick = {
                                        val mods = modificationsInput
                                            .split(",")
                                            .map { it.trim() }
                                            .filter { it.isNotEmpty() }
                                            .ifEmpty { listOf("Adjust portion or verify lab values") }
                                        viewModel.submitReviewDecision(
                                            patientPendingTicket.id,
                                            "request_modification",
                                            notesInput,
                                            mods
                                        )
                                    },
                                    modifier = Modifier.weight(1f)
                                ) { Text("Edit", fontSize = 12.sp) }
                                OutlinedButton(
                                    onClick = {
                                        viewModel.submitReviewDecision(patientPendingTicket.id, "reject", notesInput)
                                    },
                                    modifier = Modifier.weight(1f)
                                ) { Text("Reject", fontSize = 12.sp) }
                            }
                        }

                        viewModel.reviewStatusMessage?.let { msg ->
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(text = msg, fontSize = 12.sp, color = Color(0xFF1B5E20), fontWeight = FontWeight.SemiBold)
                        }
                    }
                }

                Spacer(modifier = Modifier.height(12.dp))

                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color(0xFFFFF8E1))
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(
                            text = "Patient AI Insights (Research-Gated)",
                            fontWeight = FontWeight.Bold,
                            fontSize = 15.sp,
                            color = DarkGreen
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = "Live patient ML predictions remain disabled (clinical_use_allowed = false). " +
                                "Models remain under clinical validation; health_trend requires leakage audit " +
                                "and dietary_compliance requires multi-week history.",
                            fontSize = 12.sp,
                            color = Color(0xFF5D4037),
                            lineHeight = 16.sp
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        Button(
                            onClick = onOpenAiPredictions,
                            colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = "Open Research AI Models (3/3)",
                                color = Color.White,
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.sp
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(32.dp))
        }
    }
}

@Composable
private fun PatientInfoRow(label: String, value: String) {
    Column {
        Text(text = label, fontSize = 12.sp, color = Color.Gray)
        Spacer(modifier = Modifier.height(2.dp))
        Text(text = value, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, color = DarkGreen)
    }
}
