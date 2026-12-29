package com.example.nutricare.ui.dashboard

import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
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
    var showReviewHistory by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.refreshDietAndAnalysis()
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
                            val slotOrder = mapOf(
                                "breakfast" to 0,
                                "mid_morning" to 1,
                                "lunch" to 2,
                                "evening_snack" to 3,
                                "dinner" to 4
                            )
                            val sortedItems = releasedPlan.items.sortedBy {
                                slotOrder[it.mealSlot.lowercase()] ?: 99
                            }
                            Spacer(modifier = Modifier.height(10.dp))
                            Text(
                                text = "Approved Daily Diet Table (${sortedItems.size} meals)",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.sp,
                                color = Color(0xFF1B5E20)
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .border(1.dp, Color(0xFFC8E6C9), RoundedCornerShape(10.dp))
                            ) {
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .background(Color(0xFF2E7D32))
                                        .padding(horizontal = 10.dp, vertical = 8.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        text = "Meal",
                                        color = Color.White,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 12.sp,
                                        modifier = Modifier.weight(0.26f)
                                    )
                                    Text(
                                        text = "Recommended Food",
                                        color = Color.White,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 12.sp,
                                        modifier = Modifier.weight(0.54f)
                                    )
                                    Text(
                                        text = "Action",
                                        color = Color.White,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 12.sp,
                                        modifier = Modifier.weight(0.20f)
                                    )
                                }
                                sortedItems.forEachIndexed { index, item ->
                                    val rowBg = if (index % 2 == 0) Color.White else Color(0xFFF1F8E9)
                                    HorizontalDivider(color = Color(0xFFC8E6C9), thickness = 1.dp)
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .background(rowBg)
                                            .padding(horizontal = 10.dp, vertical = 8.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text(
                                            text = formatMealSlotLabel(item.mealSlot),
                                            fontWeight = FontWeight.SemiBold,
                                            fontSize = 12.sp,
                                            color = Color(0xFF1B5E20),
                                            modifier = Modifier
                                                .weight(0.26f)
                                                .padding(end = 6.dp)
                                        )
                                        Text(
                                            text = item.foodName,
                                            fontSize = 12.sp,
                                            color = Color(0xFF1F2D24),
                                            modifier = Modifier
                                                .weight(0.54f)
                                                .padding(end = 6.dp)
                                        )
                                        Text(
                                            text = "✓ Follow",
                                            fontWeight = FontWeight.Bold,
                                            fontSize = 11.sp,
                                            color = Color(0xFF2E7D32),
                                            maxLines = 1,
                                            softWrap = false,
                                            modifier = Modifier.weight(0.20f)
                                        )
                                    }
                                }
                            }
                        }

                        if (matchedAnalysis != null && matchedAnalysis.actions.isNotEmpty()) {
                            val followActions = matchedAnalysis.actions.filter {
                                it.recommendedAction in setOf("RETAIN_CANDIDATE", "ADD_CANDIDATE", "SUBSTITUTE_CANDIDATE")
                            }
                            val limitActions = matchedAnalysis.actions.filter {
                                it.recommendedAction in setOf("MODIFY_CANDIDATE", "REDUCE_CANDIDATE", "REPLACE_CANDIDATE", "BLOCK_OR_AVOID")
                            }
                            if ((releasedPlan == null || releasedPlan.items.isEmpty()) && followActions.isNotEmpty()) {
                                Spacer(modifier = Modifier.height(10.dp))
                                Text(
                                    text = "Recommended Foods Table (${followActions.size})",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 13.sp,
                                    color = Color(0xFF1B5E20)
                                )
                                Spacer(modifier = Modifier.height(6.dp))
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(10.dp))
                                        .border(1.dp, Color(0xFFC8E6C9), RoundedCornerShape(10.dp))
                                ) {
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .background(Color(0xFF2E7D32))
                                            .padding(horizontal = 10.dp, vertical = 8.dp)
                                    ) {
                                        Text("Food", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.60f))
                                        Text("Swap / Tip", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.40f))
                                    }
                                    followActions.forEachIndexed { index, act ->
                                        val rowBg = if (index % 2 == 0) Color.White else Color(0xFFF1F8E9)
                                        val altName = act.alternatives.firstOrNull()?.let { it["food_name"] ?: it["name"] }?.toString()
                                            ?: "Approved"
                                        HorizontalDivider(color = Color(0xFFC8E6C9), thickness = 1.dp)
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .background(rowBg)
                                                .padding(horizontal = 10.dp, vertical = 8.dp),
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text(act.foodName, fontSize = 12.sp, color = Color(0xFF1F2D24), modifier = Modifier.weight(0.60f).padding(end = 6.dp))
                                            Text(altName, fontSize = 11.sp, color = Color(0xFF2E7D32), fontWeight = FontWeight.Medium, modifier = Modifier.weight(0.40f))
                                        }
                                    }
                                }
                            }
                            if (limitActions.isNotEmpty()) {
                                Spacer(modifier = Modifier.height(10.dp))
                                Text(
                                    text = "Foods to Limit / Modify (${limitActions.size})",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 12.sp,
                                    color = Color(0xFFE65100)
                                )
                                Spacer(modifier = Modifier.height(4.dp))
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(10.dp))
                                        .border(1.dp, Color(0xFFFFCCBC), RoundedCornerShape(10.dp))
                                ) {
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .background(Color(0xFFE65100))
                                            .padding(horizontal = 10.dp, vertical = 6.dp)
                                    ) {
                                        Text("Food", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.44f))
                                        Text("Action", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.22f))
                                        Text("Alternative", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.34f))
                                    }
                                    limitActions.forEachIndexed { index, act ->
                                        val rowBg = if (index % 2 == 0) Color.White else Color(0xFFFFF3E0)
                                        val label = patientFriendlyActionLabel(FoodActionCategory.fromWire(act.recommendedAction))
                                        val altName = act.alternatives.firstOrNull()?.let { it["food_name"] ?: it["name"] }?.toString()
                                            ?: act.modifications.firstOrNull()
                                            ?: "Reduce portion"
                                        HorizontalDivider(color = Color(0xFFFFCCBC), thickness = 1.dp)
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .background(rowBg)
                                                .padding(horizontal = 10.dp, vertical = 7.dp),
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text(act.foodName, fontSize = 12.sp, color = Color(0xFF4E342E), modifier = Modifier.weight(0.44f).padding(end = 4.dp))
                                            Text(label, fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFFE65100), maxLines = 1, softWrap = false, modifier = Modifier.weight(0.22f))
                                            Text(altName, fontSize = 11.sp, color = Color(0xFF4E342E), modifier = Modifier.weight(0.34f))
                                        }
                                    }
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
                Text(
                    text = "Shows how each food fits your health profile: Follow, Modify, Limit, Swap, or Avoid.",
                    fontSize = 12.sp,
                    color = Color.Gray
                )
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
                val slotOrder = mapOf(
                    "breakfast" to 0,
                    "mid_morning" to 1,
                    "lunch" to 2,
                    "evening_snack" to 3,
                    "dinner" to 4
                )
                val sortedPlanItems = latestPlan.items.sortedBy {
                    slotOrder[it.mealSlot.lowercase()] ?: 99
                }
                Spacer(modifier = Modifier.height(8.dp))
                Text("Educational ${latestPlan.planScope.uppercase()} Meal Plan", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = DarkGreen)
                Spacer(modifier = Modifier.height(8.dp))
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(
                            text = if (latestPlan.patientReleaseAllowed) "Doctor Released • Educational Plan" else "Pending Doctor Release",
                            fontWeight = FontWeight.SemiBold,
                            color = DarkGreen,
                            fontSize = 13.sp
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .border(1.dp, Color(0xFFC8E6C9), RoundedCornerShape(10.dp))
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .background(Color(0xFF2E7D32))
                                    .padding(horizontal = 10.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text("Meal", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.26f))
                                Text("Food", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.52f))
                                Text("Safety", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 12.sp, modifier = Modifier.weight(0.22f))
                            }
                            sortedPlanItems.forEachIndexed { index, item ->
                                val rowBg = if (index % 2 == 0) Color.White else Color(0xFFF1F8E9)
                                val safetyText = if (item.allergenSafetyStatus.equals("SAFE_VERIFIED", ignoreCase = true)) "Safe" else "Check"
                                val safetyColor = if (safetyText == "Safe") Color(0xFF2E7D32) else Color(0xFFE65100)
                                HorizontalDivider(color = Color(0xFFC8E6C9), thickness = 1.dp)
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .background(rowBg)
                                        .padding(horizontal = 10.dp, vertical = 8.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        text = formatMealSlotLabel(item.mealSlot),
                                        fontWeight = FontWeight.SemiBold,
                                        fontSize = 12.sp,
                                        color = Color(0xFF1B5E20),
                                        modifier = Modifier.weight(0.26f).padding(end = 4.dp)
                                    )
                                    Text(
                                        text = item.foodName,
                                        fontSize = 12.sp,
                                        color = Color(0xFF1F2D24),
                                        modifier = Modifier.weight(0.52f).padding(end = 4.dp)
                                    )
                                    Text(
                                        text = safetyText,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 11.sp,
                                        color = safetyColor,
                                        maxLines = 1,
                                        softWrap = false,
                                        modifier = Modifier.weight(0.22f)
                                    )
                                }
                            }
                        }
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(latestPlan.disclaimer, fontSize = 11.sp, color = Color.Gray)
                    }
                }
            }

            // Section 5: Doctor Review Status (latest by default, collapsible history)
            if (state.reviews.isNotEmpty()) {
                val visibleReviews = if (showReviewHistory) state.reviews else state.reviews.take(1)
                Spacer(modifier = Modifier.height(14.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Doctor Review Status", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = DarkGreen)
                    if (state.reviews.size > 1) {
                        TextButton(onClick = { showReviewHistory = !showReviewHistory }) {
                            Text(
                                text = if (showReviewHistory) "Show Latest Only" else "History (${state.reviews.size})",
                                color = DarkGreen,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.SemiBold
                            )
                        }
                    }
                }
                Spacer(modifier = Modifier.height(6.dp))
                visibleReviews.forEach { rev ->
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

            Spacer(modifier = Modifier.height(28.dp))
        }
    }
}

private fun formatMealSlotLabel(rawSlot: String): String {
    return when (rawSlot.lowercase()) {
        "breakfast" -> "Breakfast"
        "mid_morning" -> "Mid-Morning"
        "lunch" -> "Lunch"
        "evening_snack" -> "Evening Snack"
        "dinner" -> "Dinner"
        else -> rawSlot.replace("_", " ").replaceFirstChar { it.uppercase() }
    }
}

private fun patientFriendlyActionLabel(category: FoodActionCategory): String {
    return when (category) {
        FoodActionCategory.RETAIN -> "Follow"
        FoodActionCategory.MODIFY -> "Modify"
        FoodActionCategory.REDUCE -> "Limit"
        FoodActionCategory.REPLACE -> "Swap"
        FoodActionCategory.BLOCK -> "Avoid"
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
    val badgeLabel = patientFriendlyActionLabel(category).uppercase()
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White)
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = action.foodName,
                    fontWeight = FontWeight.Bold,
                    fontSize = 15.sp,
                    color = DarkGreen,
                    modifier = Modifier.weight(1f),
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.width(8.dp))
                Surface(color = badgeColor.copy(alpha = 0.14f), shape = RoundedCornerShape(8.dp)) {
                    Text(
                        text = badgeLabel,
                        color = badgeColor,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        softWrap = false,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
                    )
                }
            }
            Spacer(modifier = Modifier.height(6.dp))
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
