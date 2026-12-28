package com.example.nutricare.ui.dashboard

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.data.remote.FoodActionCategory
import com.example.nutricare.data.remote.FoodActionSuggestionDto

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DietPlanAndAnalysisScreen(
    viewModel: PatientCareViewModel,
    onNavigateBack: () -> Unit
) {
    val state by viewModel.uiState.collectAsState()
    var mealDate by remember { mutableStateOf("2026-12-17") }
    var mealType by remember { mutableStateOf("breakfast") }
    var foodName by remember { mutableStateOf("") }
    var quantityText by remember { mutableStateOf("100") }
    var quantityUnit by remember { mutableStateOf("g") }
    var analysisQuery by remember { mutableStateOf("Analyze my logged foods, cautions, and educational meal plan.") }
    var selectedScope by remember { mutableStateOf("daily") }
    var diseaseInput by remember { mutableStateOf("type2_diabetes") }
    var alternativeFoodInput by remember { mutableStateOf("Rice") }

    LaunchedEffect(Unit) {
        viewModel.refreshDietAndAnalysis()
        viewModel.loadMlStatus()
    }

    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { Text("Food Analysis & Meal Plan", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.refreshDietAndAnalysis() }) {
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
            Surface(color = BadgeBg, shape = RoundedCornerShape(16.dp)) {
                Text(
                    text = "RESEARCH & EDUCATIONAL PREVIEW (NON-CLINICAL)",
                    color = DarkGreen,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = "Outputs require clinician verification and keep clinical_use_allowed = false.",
                fontSize = 12.sp,
                color = Color.DarkGray
            )
            Spacer(modifier = Modifier.height(12.dp))

            if (state.isLoading) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen)
                Spacer(modifier = Modifier.height(12.dp))
            }
            state.errorMessage?.let { err ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(err, color = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.padding(12.dp), fontSize = 13.sp)
                }
                Spacer(modifier = Modifier.height(12.dp))
            }
            state.statusMessage?.let { msg ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = Color(0xFFE8F5E9)),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(msg, color = DarkGreen, modifier = Modifier.padding(12.dp), fontSize = 13.sp)
                }
                Spacer(modifier = Modifier.height(12.dp))
            }

            // Section 1: Current Food Logging
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Log Current Food", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
                    Spacer(modifier = Modifier.height(8.dp))
                    OutlinedTextField(
                        value = foodName,
                        onValueChange = { foodName = it },
                        label = { Text("Food Name (e.g. Steamed Idli, Ragi Kali)") },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = quantityText,
                            onValueChange = { quantityText = it },
                            label = { Text("Qty") },
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                            modifier = Modifier.weight(1f)
                        )
                        OutlinedTextField(
                            value = quantityUnit,
                            onValueChange = { quantityUnit = it },
                            label = { Text("Unit") },
                            modifier = Modifier.weight(1f)
                        )
                        OutlinedTextField(
                            value = mealType,
                            onValueChange = { mealType = it },
                            label = { Text("Meal") },
                            modifier = Modifier.weight(1f)
                        )
                    }
                    Spacer(modifier = Modifier.height(10.dp))
                    Button(
                        onClick = {
                            val qty = quantityText.toDoubleOrNull() ?: 0.0
                            viewModel.addFoodLog(mealDate, mealType, foodName, qty, quantityUnit)
                            if (qty > 0 && foodName.isNotBlank()) foodName = ""
                        },
                        colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Save Food Log")
                    }
                    if (state.foodLogs.isNotEmpty()) {
                        Spacer(modifier = Modifier.height(8.dp))
                        Text("Recent Logged Foods (${state.foodLogs.size})", fontWeight = FontWeight.SemiBold, fontSize = 13.sp, color = DarkGreen)
                        state.foodLogs.take(4).forEach { log ->
                            Text(
                                text = "• ${log.foodName} (${log.quantity} ${log.quantityUnit}, ${log.mealType})",
                                fontSize = 13.sp,
                                color = Color.DarkGray
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            // Highlighted Top Summary: Latest Doctor-Approved or Modification-Requested Recommendation
            val approvedReview = state.reviews.firstOrNull {
                it.approvalState.equals("APPROVED_FOR_EDUCATIONAL_REVIEW", ignoreCase = true)
            } ?: state.reviews.firstOrNull {
                it.approvalState.equals("MODIFICATION_REQUESTED", ignoreCase = true)
            }
            val releasedPlan = state.mealPlans.firstOrNull { it.patientReleaseAllowed }
            if (approvedReview != null || releasedPlan != null) {
                val isApproved = approvedReview?.approvalState?.equals("APPROVED_FOR_EDUCATIONAL_REVIEW", ignoreCase = true) == true ||
                    (approvedReview == null && releasedPlan != null)
                val matchedAnalysis = state.analyses.firstOrNull { it.id == approvedReview?.analysisId }
                    ?: state.analyses.firstOrNull()
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(
                        containerColor = if (isApproved) Color(0xFFE8F5E9) else Color(0xFFFFF8E1)
                    ),
                    elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(
                            text = if (isApproved)
                                "DOCTOR APPROVED — FOODS TO FOLLOW"
                            else
                                "DOCTOR REQUESTED MODIFICATIONS",
                            fontWeight = FontWeight.ExtraBold,
                            fontSize = 12.sp,
                            color = if (isApproved) Color(0xFF1B5E20) else Color(0xFFE65100)
                        )
                        if (approvedReview != null) {
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = "Ticket ${approvedReview.id.take(8)} • ${approvedReview.approvalState.replace('_', ' ')}",
                                fontWeight = FontWeight.Bold,
                                fontSize = 14.sp,
                                color = DarkGreen
                            )
                            approvedReview.decision?.let { dec ->
                                Spacer(modifier = Modifier.height(4.dp))
                                Text(
                                    text = "Doctor Notes: ${dec.clinicalNotes}",
                                    fontSize = 13.sp,
                                    color = Color(0xFF1F2D24)
                                )
                                if (dec.requestedModifications.isNotEmpty()) {
                                    Spacer(modifier = Modifier.height(4.dp))
                                    Text(
                                        text = "Modifications: ${dec.requestedModifications.joinToString("; ")}",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = Color(0xFF1565C0)
                                    )
                                }
                            }
                        }

                        if (releasedPlan != null && releasedPlan.items.isNotEmpty()) {
                            Spacer(modifier = Modifier.height(10.dp))
                            Text(
                                text = "Approved Daily Foods to Follow (${releasedPlan.items.size}):",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.sp,
                                color = Color(0xFF1B5E20)
                            )
                            Spacer(modifier = Modifier.height(4.dp))
                            releasedPlan.items.forEach { item ->
                                Text(
                                    text = "✓ ${item.mealSlot.replaceFirstChar { it.uppercase() }}: ${item.foodName}" +
                                        (item.portionDescription?.takeIf { it.isNotBlank() }?.let { " ($it)" } ?: ""),
                                    fontSize = 13.sp,
                                    color = Color(0xFF1F2D24),
                                    modifier = Modifier.padding(vertical = 2.dp)
                                )
                            }
                        }

                        if (matchedAnalysis != null && matchedAnalysis.actions.isNotEmpty()) {
                            val followActions = matchedAnalysis.actions.filter {
                                it.recommendedAction in setOf("RETAIN_CANDIDATE", "ADD_CANDIDATE", "SUBSTITUTE_CANDIDATE")
                            }
                            val limitActions = matchedAnalysis.actions.filter {
                                it.recommendedAction in setOf("MODIFY_CANDIDATE", "AVOID_CANDIDATE")
                            }
                            if (followActions.isNotEmpty()) {
                                Spacer(modifier = Modifier.height(10.dp))
                                Text(
                                    text = "Recommended Foods for Your Health (${followActions.size}):",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 12.sp,
                                    color = Color(0xFF1B5E20)
                                )
                                followActions.forEach { act ->
                                    val altName = act.alternatives.firstOrNull()?.let { it["food_name"] ?: it["name"] }?.toString()
                                    val alt = altName?.takeIf { it.isNotBlank() }?.let { " → Try: $it" } ?: ""
                                    val why = act.reason?.takeIf { it.isNotBlank() }?.let { " ($it)" } ?: ""
                                    Text(
                                        text = "✓ ${act.foodName}$alt$why",
                                        fontSize = 12.sp,
                                        color = Color(0xFF263238),
                                        modifier = Modifier.padding(vertical = 1.dp)
                                    )
                                }
                            }
                            if (limitActions.isNotEmpty()) {
                                Spacer(modifier = Modifier.height(8.dp))
                                Text(
                                    text = "Foods to Limit / Modify (${limitActions.size}):",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 12.sp,
                                    color = Color(0xFFE65100)
                                )
                                limitActions.forEach { act ->
                                    val label = if (act.recommendedAction == "AVOID_CANDIDATE") "Avoid" else "Modify"
                                    val altName = act.alternatives.firstOrNull()?.let { it["food_name"] ?: it["name"] }?.toString()
                                        ?: act.modifications.firstOrNull()
                                    val alt = altName?.takeIf { it.isNotBlank() }?.let { " → Alternative: $it" } ?: ""
                                    Text(
                                        text = "• [$label] ${act.foodName}$alt",
                                        fontSize = 12.sp,
                                        color = Color(0xFF4E342E),
                                        modifier = Modifier.padding(vertical = 1.dp)
                                    )
                                }
                            }
                        }
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = "Educational prototype only (clinical_use_allowed = false).",
                            fontSize = 10.sp,
                            color = Color.Gray
                        )
                    }
                }
                Spacer(modifier = Modifier.height(14.dp))
            }

            // Section 2: Trigger Complete Analysis + Daily/Weekly Educational Plan
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Run AI Food Analysis & Review Request", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
                    Spacer(modifier = Modifier.height(8.dp))
                    OutlinedTextField(
                        value = analysisQuery,
                        onValueChange = { analysisQuery = it },
                        label = { Text("Question / Focus") },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(
                            selected = selectedScope == "daily",
                            onClick = { selectedScope = "daily" },
                            label = { Text("Daily Plan") }
                        )
                        FilterChip(
                            selected = selectedScope == "weekly",
                            onClick = { selectedScope = "weekly" },
                            label = { Text("Weekly Plan") }
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Button(
                        onClick = { viewModel.runCompleteAnalysis(analysisQuery, selectedScope) },
                        colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Analyze Logged Foods & Submit Review")
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            // Section 3: Five-Category Food Action Suggestions
            val latestAnalysis = state.analyses.firstOrNull()
            if (latestAnalysis != null) {
                Text("Food Action Evaluation (${latestAnalysis.actions.size})", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = DarkGreen)
                Spacer(modifier = Modifier.height(8.dp))
                latestAnalysis.actions.forEach { action ->
                    FoodActionCard(action)
                    Spacer(modifier = Modifier.height(8.dp))
                }
            }

            // Section 4: Educational Meal Plans (prefer latest doctor-released plan)
            val latestPlan = state.mealPlans.firstOrNull { it.patientReleaseAllowed }
                ?: state.mealPlans.firstOrNull()
            if (latestPlan != null) {
                Spacer(modifier = Modifier.height(8.dp))
                Text("Educational ${latestPlan.planScope.uppercase()} Meal Plan", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = DarkGreen)
                Spacer(modifier = Modifier.height(8.dp))
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text("Status: ${latestPlan.status} (${latestPlan.sourceMode})", fontWeight = FontWeight.SemiBold, color = DarkGreen, fontSize = 13.sp)
                        Text(
                            text = "Doctor Released: ${latestPlan.patientReleaseAllowed} | Clinical Use Allowed: ${latestPlan.clinicalUseAllowed}",
                            fontSize = 12.sp,
                            color = Color.DarkGray
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        latestPlan.items.forEach { item ->
                            Text(
                                text = "Day ${item.dayNumber} • ${item.mealSlot}: ${item.foodName} (${item.portionDescription ?: "1 serving"}) [Allergen: ${item.allergenSafetyStatus}]",
                                fontSize = 13.sp,
                                modifier = Modifier.padding(vertical = 2.dp)
                            )
                        }
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(latestPlan.disclaimer, fontSize = 11.sp, color = Color.Gray)
                    }
                }
            }

            // Section 5: Doctor Review Status
            if (state.reviews.isNotEmpty()) {
                Spacer(modifier = Modifier.height(14.dp))
                Text("Doctor Review Status (${state.reviews.size})", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = DarkGreen)
                Spacer(modifier = Modifier.height(8.dp))
                state.reviews.forEach { rev ->
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(14.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White)
                    ) {
                        Column(modifier = Modifier.padding(14.dp)) {
                            val isApproved = rev.approvalState.equals("APPROVED_FOR_EDUCATIONAL_REVIEW", ignoreCase = true)
                            if (isApproved) {
                                Surface(
                                    color = Color(0xFFE8F5E9),
                                    shape = RoundedCornerShape(8.dp),
                                    modifier = Modifier.padding(bottom = 6.dp)
                                ) {
                                    Text(
                                        text = "DOCTOR APPROVED — EDUCATIONAL REGULAR PLAN",
                                        color = Color(0xFF1B5E20),
                                        fontSize = 10.sp,
                                        fontWeight = FontWeight.Bold,
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                                    )
                                }
                            }
                            Text("Ticket ${rev.id.take(8)} — ${rev.approvalState}", fontWeight = FontWeight.Bold, color = DarkGreen)
                            Text(
                                text = "Pending Actions: ${rev.pendingActionCount} • Blocked Foods: ${rev.blockedFoodCount} • Clinical Use Allowed: ${rev.clinicalUseAllowed}",
                                fontSize = 12.sp,
                                color = Color.DarkGray
                            )
                            rev.decision?.let { dec ->
                                Spacer(modifier = Modifier.height(4.dp))
                                Text("Clinician Decision (${dec.decision}): ${dec.clinicalNotes}", fontSize = 13.sp, color = Color(0xFF1B5E20))
                                if (dec.requestedModifications.isNotEmpty()) {
                                    Text(
                                        text = "Requested Modifications: ${dec.requestedModifications.joinToString("; ")}",
                                        fontSize = 12.sp,
                                        color = Color(0xFF1565C0)
                                    )
                                }
                            }
                        }
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            // Section 6: Disease Education & Food Alternatives
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Disease Education & Food Alternatives", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
                    Spacer(modifier = Modifier.height(8.dp))
                    OutlinedTextField(
                        value = diseaseInput,
                        onValueChange = { diseaseInput = it },
                        label = { Text("Condition (type2_diabetes, hypertension, masld)") },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    Button(
                        onClick = { viewModel.lookupDiseaseExplanation(diseaseInput) },
                        colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Explain Disease Nutrition")
                    }
                    state.diseaseExplanation?.let { exp ->
                        Spacer(modifier = Modifier.height(8.dp))
                        Text(
                            text = "${exp.diseaseName} [${exp.status}] (clinical_use_allowed=${exp.clinicalUseAllowed})",
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 13.sp,
                            color = DarkGreen
                        )
                        exp.description?.let { Text(it, fontSize = 12.sp, color = Color.DarkGray) }
                    }
                    Spacer(modifier = Modifier.height(10.dp))
                    OutlinedTextField(
                        value = alternativeFoodInput,
                        onValueChange = { alternativeFoodInput = it },
                        label = { Text("Food Name for Alternatives") },
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    OutlinedButton(
                        onClick = { viewModel.lookupFoodAlternatives(alternativeFoodInput) },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Find Food Alternatives", color = DarkGreen)
                    }
                    state.foodAlternatives?.let { alt ->
                        Spacer(modifier = Modifier.height(8.dp))
                        Text(
                            text = "${alt.currentFood}: ${alt.status} (${alt.alternatives.size} options, doctor_review_required=${alt.doctorReviewRequired})",
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 12.sp,
                            color = DarkGreen
                        )
                        alt.alternatives.take(4).forEach { opt ->
                            Text("• ${opt["food_name"] ?: opt.toString()}", fontSize = 12.sp, color = Color.DarkGray)
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            // Section 7: Research-Only ML Models Diagnostics (Non-Clinical)
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("ML Models Status (Research-Only)", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = DarkGreen)
                    Spacer(modifier = Modifier.height(4.dp))
                    val st = state.mlStatus
                    if (st != null) {
                        Text(
                            text = "Status: ${st.serviceStatus} | Models: ${st.loadedModels}/${st.totalModels} (${st.totalInputFeatures} features)",
                            fontSize = 13.sp,
                            color = DarkGreen
                        )
                        Text(
                            text = "live_patient_ml_predictions_allowed=${st.livePatientMlPredictionsAllowed} | clinical_use_allowed=${st.clinicalUseAllowed}",
                            fontSize = 11.sp,
                            color = Color.DarkGray
                        )
                        Text("• Model 1 Food Ordering (28f): Not nutritional suitability", fontSize = 12.sp, color = Color.Gray)
                        Text("• Model 2 Dietary Compliance (8f): Experimental rate estimate", fontSize = 12.sp, color = Color.Gray)
                        Text("• Model 3 Health Trend (14f): Experimental class (not medical diagnosis)", fontSize = 12.sp, color = Color.Gray)
                    } else {
                        Text("ML gateway status pending or restricted.", fontSize = 12.sp, color = Color.Gray)
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    OutlinedButton(
                        onClick = { viewModel.runSyntheticMlDiagnostic() },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Run Authorized Synthetic ML Diagnostic", color = DarkGreen)
                    }
                    state.mlSyntheticResult?.let { mlRes ->
                        Spacer(modifier = Modifier.height(8.dp))
                        Text(
                            text = "Synthetic Preview [${mlRes.mode}] (clinical=${mlRes.clinicalUseAllowed}):",
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 12.sp,
                            color = DarkGreen
                        )
                        mlRes.foodRecommendation?.let { Text("M1 Ordering: pred=${it.prediction} — ${it.interpretation}", fontSize = 11.sp, color = Color.DarkGray) }
                        mlRes.dietaryCompliance?.let { Text("M2 Compliance: pred=${it.prediction} — ${it.interpretation}", fontSize = 11.sp, color = Color.DarkGray) }
                        mlRes.healthTrend?.let { Text("M3 Health Trend: pred=${it.prediction} — ${it.interpretation}", fontSize = 11.sp, color = Color.DarkGray) }
                    }
                }
            }

            Spacer(modifier = Modifier.height(28.dp))
        }
    }
}

@Composable
private fun FoodActionCard(action: FoodActionSuggestionDto) {
    val category = FoodActionCategory.fromWire(action.recommendedAction)
    val badgeColor = when (category) {
        FoodActionCategory.RETAIN -> Color(0xFF2E7D32)
        FoodActionCategory.MODIFY -> Color(0xFF1565C0)
        FoodActionCategory.REDUCE -> Color(0xFFEF6C00)
        FoodActionCategory.REPLACE -> Color(0xFF6A1B9A)
        FoodActionCategory.BLOCK -> Color(0xFFC62828)
    }
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White)
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(action.foodName, fontWeight = FontWeight.Bold, fontSize = 15.sp, color = DarkGreen)
                Surface(color = badgeColor.copy(alpha = 0.14f), shape = RoundedCornerShape(8.dp)) {
                    Text(
                        text = category.label.uppercase(),
                        color = badgeColor,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                    )
                }
            }
            Spacer(modifier = Modifier.height(4.dp))
            action.reason?.let { Text("Reason: $it", fontSize = 13.sp, color = Color.DarkGray) }
            Text(
                text = "Evidence: ${action.evidenceStatus} | Review: ${action.reviewStatus} | Clinical Approved: ${action.clinicalUseAllowed}",
                fontSize = 11.sp,
                color = Color.Gray
            )
            if (action.warnings.isNotEmpty()) {
                Text("Warnings: ${action.warnings.joinToString("; ")}", fontSize = 12.sp, color = Color(0xFFB71C1C))
            }
            if (action.modifications.isNotEmpty()) {
                Text("Modifications: ${action.modifications.joinToString("; ")}", fontSize = 12.sp, color = DarkGreen)
            }
        }
    }
}
