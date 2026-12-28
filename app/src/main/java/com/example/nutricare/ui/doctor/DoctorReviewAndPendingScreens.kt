package com.example.nutricare.ui.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorApprovalPendingScreen(
    email: String?,
    onNavigateBack: () -> Unit
) {
    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Verification Pending", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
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
                .padding(horizontal = 24.dp),
            verticalArrangement = Arrangement.Center
        ) {
            Surface(color = BadgeBg, shape = RoundedCornerShape(16.dp)) {
                Text(
                    text = "ADMIN VERIFICATION REQUIRED",
                    color = DarkGreen,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }
            Spacer(modifier = Modifier.height(14.dp))
            Text(
                text = "Doctor Account Pending Approval",
                fontSize = 24.sp,
                fontWeight = FontWeight.ExtraBold,
                color = DarkGreen
            )
            Spacer(modifier = Modifier.height(10.dp))
            Text(
                text = "Account ${email ?: ""} is awaiting administrator verification. Doctor Portal features, patient assignments, and review approvals remain locked until approved.",
                fontSize = 14.sp,
                color = Color.DarkGray
            )
            Spacer(modifier = Modifier.height(24.dp))
            Button(
                onClick = onNavigateBack,
                colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Return to Login")
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorReviewQueueScreen(
    viewModel: DoctorPortalViewModel,
    onNavigateBack: () -> Unit
) {
    var showHistory by remember { mutableStateOf(false) }
    var notesInput by remember { mutableStateOf("") }
    var modificationsInput by remember { mutableStateOf("") }
    var selectedTicketId by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        viewModel.loadReviewQueue()
    }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Clinician Review Queue", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.loadReviewQueue() }) {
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
                .padding(horizontal = 20.dp)
        ) {
            Text(
                text = "Clinician review authorizes educational preview only and preserves system clinical_use_allowed = false.",
                fontSize = 12.sp,
                color = Color.DarkGray
            )
            Spacer(modifier = Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = !showHistory,
                    onClick = { showHistory = false },
                    label = { Text("Queue (${viewModel.reviewQueue.size})") }
                )
                FilterChip(
                    selected = showHistory,
                    onClick = { showHistory = true },
                    label = { Text("History (${viewModel.reviewHistory.size})") }
                )
            }
            Spacer(modifier = Modifier.height(10.dp))

            if (viewModel.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen)
                Spacer(modifier = Modifier.height(10.dp))
            }
            viewModel.errorMessage?.let { err ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)
                ) {
                    Text(err, color = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.padding(12.dp))
                }
                Spacer(modifier = Modifier.height(10.dp))
            }
            viewModel.reviewStatusMessage?.let { msg ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = Color(0xFFE8F5E9))
                ) {
                    Text(msg, color = DarkGreen, modifier = Modifier.padding(12.dp))
                }
                Spacer(modifier = Modifier.height(10.dp))
            }

            val itemsToShow = if (showHistory) viewModel.reviewHistory else viewModel.reviewQueue
            if (itemsToShow.isEmpty() && !viewModel.isLoading) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Text(
                        text = if (showHistory)
                            "No completed review decisions yet."
                        else
                            "No pending reviews in queue. Switch to History to view completed decisions.",
                        fontSize = 13.sp,
                        color = Color.DarkGray,
                        modifier = Modifier.padding(16.dp)
                    )
                }
            }
            itemsToShow.forEach { req ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text("Ticket ${req.id.take(8)} — ${req.approvalState}", fontWeight = FontWeight.Bold, color = DarkGreen)
                        Text(
                            text = "Patient: ${req.patientId.take(8)} • Actions: ${req.pendingActionCount} • Blocked: ${req.blockedFoodCount}",
                            fontSize = 12.sp,
                            color = Color.DarkGray
                        )
                        if (req.checklist.isNotEmpty()) {
                            Text("Checklist: ${req.checklist.joinToString("; ")}", fontSize = 11.sp, color = Color.Gray)
                        }
                        req.decision?.let { dec ->
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = "Recorded Decision (${dec.decision}): ${dec.clinicalNotes} | clinical_use_allowed=${dec.clinicalUseAllowed}",
                                fontSize = 12.sp,
                                color = DarkGreen
                            )
                            if (dec.requestedModifications.isNotEmpty()) {
                                Text(
                                    text = "Requested Modifications: ${dec.requestedModifications.joinToString("; ")}",
                                    fontSize = 11.sp,
                                    color = Color.DarkGray
                                )
                            }
                        } ?: run {
                            Spacer(modifier = Modifier.height(8.dp))
                            if (selectedTicketId == req.id) {
                                val foodData = viewModel.selectedPatientFoodAnalysis
                                val matchedAnalysis = foodData?.analyses?.firstOrNull { it.id == req.analysisId }
                                    ?: foodData?.analyses?.firstOrNull()
                                if (matchedAnalysis != null && matchedAnalysis.actions.isNotEmpty()) {
                                    Surface(
                                        color = Color(0xFFF1F8E9),
                                        shape = RoundedCornerShape(10.dp),
                                        modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp)
                                    ) {
                                        Column(modifier = Modifier.padding(10.dp)) {
                                            Text(
                                                "Patient Food Recommendations (${matchedAnalysis.actions.size})",
                                                fontWeight = FontWeight.Bold,
                                                fontSize = 12.sp,
                                                color = DarkGreen
                                            )
                                            Spacer(modifier = Modifier.height(4.dp))
                                            matchedAnalysis.actions.forEach { act ->
                                                Text(
                                                    text = "• ${act.foodName}: ${act.recommendedAction}" +
                                                        (act.reason?.takeIf { it.isNotBlank() }?.let { " — $it" } ?: ""),
                                                    fontSize = 11.5.sp,
                                                    color = Color(0xFF2E3B32),
                                                    modifier = Modifier.padding(vertical = 1.dp)
                                                )
                                            }
                                        }
                                    }
                                }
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
                                    placeholder = { Text("e.g. Reduce white rice to 100g, add extra sambar") },
                                    modifier = Modifier.fillMaxWidth()
                                )
                                Spacer(modifier = Modifier.height(6.dp))
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Button(
                                        onClick = { viewModel.submitReviewDecision(req.id, "approve", notesInput) },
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
                                                req.id,
                                                "request_modification",
                                                notesInput,
                                                mods
                                            )
                                        },
                                        modifier = Modifier.weight(1f)
                                    ) { Text("Modify", fontSize = 12.sp) }
                                    OutlinedButton(
                                        onClick = { viewModel.submitReviewDecision(req.id, "reject", notesInput) },
                                        modifier = Modifier.weight(1f)
                                    ) { Text("Reject", fontSize = 12.sp) }
                                }
                            } else {
                                Button(
                                    onClick = {
                                        selectedTicketId = req.id
                                        notesInput = "Educational plan verified for assigned patient discussion."
                                        modificationsInput = ""
                                        viewModel.loadPatientFoodAnalysis(req.patientId)
                                    },
                                    colors = ButtonDefaults.buttonColors(containerColor = DarkGreen)
                                ) {
                                    Text("Review & Decide")
                                }
                            }
                        }
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
            }
            Spacer(modifier = Modifier.height(28.dp))
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorPatientFoodHistoryScreen(
    viewModel: DoctorPortalViewModel,
    patientId: String?,
    onNavigateBack: () -> Unit
) {
    LaunchedEffect(patientId) {
        if (!patientId.isNullOrBlank()) {
            viewModel.loadPatientFoodAnalysis(patientId)
        }
    }

    val payload = viewModel.selectedPatientFoodAnalysis
    var historySearch by remember { mutableStateOf("") }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Patient Food Analysis History", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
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
                Spacer(modifier = Modifier.height(10.dp))
            }
            viewModel.errorMessage?.let { err ->
                Text(err, color = MaterialTheme.colorScheme.error)
                Spacer(modifier = Modifier.height(10.dp))
            }
            payload?.let { data ->
                val q = historySearch.trim()
                OutlinedTextField(
                    value = historySearch,
                    onValueChange = { historySearch = it },
                    placeholder = { Text("Search logged foods or recommendations...") },
                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = "Search", tint = DarkGreen) },
                    trailingIcon = {
                        if (historySearch.isNotEmpty()) {
                            IconButton(onClick = { historySearch = "" }) {
                                Icon(Icons.Default.Close, contentDescription = "Clear", tint = Color.Gray)
                            }
                        }
                    },
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth().padding(bottom = 12.dp)
                )
                val filteredLogs = if (q.isBlank()) data.foodLogs else data.foodLogs.filter {
                    it.foodName.contains(q, ignoreCase = true) || it.mealType.contains(q, ignoreCase = true)
                }
                val filteredAnalyses = if (q.isBlank()) data.analyses else data.analyses.filter { rec ->
                    rec.actions.any {
                        it.foodName.contains(q, ignoreCase = true) ||
                            it.recommendedAction.contains(q, ignoreCase = true) ||
                            it.reviewStatus.contains(q, ignoreCase = true)
                    }
                }
                Text("Logged Foods (${filteredLogs.size})", fontWeight = FontWeight.Bold, color = DarkGreen)
                filteredLogs.forEach { log ->
                    Text("• ${log.mealDate} [${log.mealType}]: ${log.foodName} (${log.quantity} ${log.quantityUnit})", fontSize = 13.sp)
                }
                Spacer(modifier = Modifier.height(14.dp))
                Text("Analyses (${filteredAnalyses.size})", fontWeight = FontWeight.Bold, color = DarkGreen)
                filteredAnalyses.forEach { rec ->
                    Card(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column(modifier = Modifier.padding(12.dp)) {
                            Text("Analysis ${rec.id.take(8)} (${rec.detectedLanguage})", fontWeight = FontWeight.Bold, color = DarkGreen)
                            rec.actions.filter {
                                q.isBlank() || it.foodName.contains(q, ignoreCase = true) || it.recommendedAction.contains(q, ignoreCase = true)
                            }.forEach { act ->
                                Text("- ${act.foodName}: ${act.recommendedAction} (${act.reviewStatus})", fontSize = 12.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorProfileScreen(
    viewModel: DoctorPortalViewModel,
    onNavigateBack: () -> Unit
) {
    val doc = viewModel.doctorProfile
    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Doctor Profile", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        }
    ) { paddingValues ->
        Column(
            modifier = Modifier.fillMaxSize().padding(paddingValues).padding(20.dp)
        ) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text(doc?.fullName ?: "Doctor", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = DarkGreen)
                    Spacer(modifier = Modifier.height(6.dp))
                    Text("Email: ${doc?.email ?: "N/A"}", fontSize = 14.sp)
                    Text("Qualification: ${doc?.qualification ?: "N/A"}", fontSize = 14.sp)
                    Text("Specialization: ${doc?.specialization ?: "N/A"}", fontSize = 14.sp)
                    Text("License: ${doc?.licenseNumber ?: "N/A"}", fontSize = 14.sp)
                    Text("Verification: ${doc?.verificationStatus ?: "pending"}", fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = DarkGreen)
                }
            }
        }
    }
}
