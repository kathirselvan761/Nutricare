package com.example.nutricare.ui.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormSectionHeader
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorRecommendationEditorScreen(
    viewModel: DoctorPortalViewModel,
    patientId: String?,
    onNavigateBack: () -> Unit
) {
    val isDraft = viewModel.editingRecommendationStatus == "DRAFT"
    val semantic = LocalNutriCareSemanticColors.current
    var showMealDialog by remember { mutableStateOf(false) }
    var editingMealIndex by remember { mutableStateOf<Int?>(null) }
    var mealDraftInDialog by remember { mutableStateOf(DoctorEditableMeal()) }
    var showSubmitConfirmDialog by remember { mutableStateOf(false) }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        text = when {
                            !isDraft -> "Submitted Recommendation"
                            viewModel.editingRecommendationId != null -> "Edit Draft Recommendation"
                            else -> "New Dietary Recommendation"
                        },
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold,
                        fontSize = 18.sp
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
            if (viewModel.isSavingRecommendation) {
                LinearProgressIndicator(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.primary
                )
            }

            // Status Banner
            Surface(
                shape = RoundedCornerShape(12.dp),
                color = if (isDraft) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.primaryContainer,
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Status: ${viewModel.editingRecommendationStatus}",
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        color = if (isDraft) MaterialTheme.colorScheme.onSecondaryContainer else MaterialTheme.colorScheme.onPrimaryContainer
                    )
                    Text(
                        text = if (isDraft) {
                            "Author this dietary plan independently for the patient. You may save a draft or submit when ready."
                        } else {
                            "Submitted recommendations are immutable (${viewModel.editingSubmittedAt ?: "timestamp recorded"}). To revise, create a new recommendation."
                        },
                        fontSize = 12.sp,
                        color = if (isDraft) MaterialTheme.colorScheme.onSecondaryContainer else MaterialTheme.colorScheme.onPrimaryContainer
                    )
                }
            }

            viewModel.recommendationSaveError?.let { err ->
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.errorContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = err,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        fontSize = 13.sp,
                        modifier = Modifier.padding(12.dp)
                    )
                }
            }

            viewModel.recommendationSaveSuccess?.let { msg ->
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = semantic.successContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = msg,
                        color = semantic.onSuccessContainer,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(12.dp)
                    )
                }
            }

            // 1. Plan Details
            FormSectionHeader(title = "1. Recommendation Details")
            FormCard {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(
                        value = viewModel.recTitle,
                        onValueChange = {
                            viewModel.recTitle = it
                            viewModel.clearRecommendationFeedback()
                        },
                        label = { Text("Recommendation Title *") },
                        placeholder = { Text("e.g., Balanced Low-Sodium Meal Plan") },
                        enabled = isDraft,
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    OutlinedTextField(
                        value = viewModel.recDietaryObjective,
                        onValueChange = {
                            viewModel.recDietaryObjective = it
                            viewModel.clearRecommendationFeedback()
                        },
                        label = { Text("Dietary Objective") },
                        placeholder = { Text("e.g., Glycemic control & steady hydration") },
                        enabled = isDraft,
                        modifier = Modifier.fillMaxWidth()
                    )

                    OutlinedTextField(
                        value = viewModel.recSummary,
                        onValueChange = {
                            viewModel.recSummary = it
                            viewModel.clearRecommendationFeedback()
                        },
                        label = { Text("Summary") },
                        placeholder = { Text("Overall dietary guidance and rationale") },
                        enabled = isDraft,
                        minLines = 2,
                        maxLines = 4,
                        modifier = Modifier.fillMaxWidth()
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        OutlinedTextField(
                            value = viewModel.recStartDate,
                            onValueChange = {
                                viewModel.recStartDate = it
                                viewModel.clearRecommendationFeedback()
                            },
                            label = { Text("Start Date") },
                            placeholder = { Text("YYYY-MM-DD") },
                            enabled = isDraft,
                            singleLine = true,
                            modifier = Modifier.weight(1f)
                        )
                        OutlinedTextField(
                            value = viewModel.recEndDate,
                            onValueChange = {
                                viewModel.recEndDate = it
                                viewModel.clearRecommendationFeedback()
                            },
                            label = { Text("End Date") },
                            placeholder = { Text("YYYY-MM-DD") },
                            enabled = isDraft,
                            singleLine = true,
                            modifier = Modifier.weight(1f)
                        )
                    }

                    OutlinedTextField(
                        value = viewModel.recDoctorComments,
                        onValueChange = {
                            viewModel.recDoctorComments = it
                            viewModel.clearRecommendationFeedback()
                        },
                        label = { Text("Doctor Comments") },
                        placeholder = { Text("Follow-up notes, portion reminders, or precautions") },
                        enabled = isDraft,
                        minLines = 2,
                        maxLines = 4,
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }

            // 2. Meal Plan Entries
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                FormSectionHeader(title = "2. Meal Entries (${viewModel.recMeals.size})")
                if (isDraft) {
                    FilledTonalButton(
                        onClick = {
                            editingMealIndex = null
                            mealDraftInDialog = DoctorEditableMeal()
                            showMealDialog = true
                        }
                    ) {
                        Icon(Icons.Default.Add, contentDescription = "Add Meal", modifier = Modifier.size(18.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("Add Meal")
                    }
                }
            }

            if (viewModel.recMeals.isEmpty()) {
                FormCard {
                    Text(
                        text = if (isDraft) {
                            "No meal entries added yet. Tap 'Add Meal' to include Breakfast, Mid-Morning, Lunch, Evening Snack, or Dinner."
                        } else {
                            "No meal entries recorded."
                        },
                        fontSize = 13.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(16.dp)
                    )
                }
            } else {
                viewModel.recMeals.forEachIndexed { index, meal ->
                    FormCard {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = "${meal.mealType}${meal.mealTime.takeIf { it.isNotBlank() }?.let { " • $it" } ?: ""}",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 13.sp,
                                    color = MaterialTheme.colorScheme.primary
                                )
                                if (isDraft) {
                                    Row {
                                        IconButton(
                                            onClick = {
                                                editingMealIndex = index
                                                mealDraftInDialog = meal
                                                showMealDialog = true
                                            }
                                        ) {
                                            Icon(
                                                imageVector = Icons.Default.Edit,
                                                contentDescription = "Edit Meal",
                                                tint = MaterialTheme.colorScheme.primary
                                            )
                                        }
                                        IconButton(onClick = { viewModel.removeMealFromDraft(index) }) {
                                            Icon(
                                                imageVector = Icons.Default.Delete,
                                                contentDescription = "Remove Meal",
                                                tint = MaterialTheme.colorScheme.error
                                            )
                                        }
                                    }
                                }
                            }
                            Text(
                                text = meal.foodName,
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 15.sp,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                            val qtyDisplay = buildString {
                                if (meal.quantityText.isNotBlank()) append(meal.quantityText)
                                if (meal.unit.isNotBlank()) {
                                    if (isNotEmpty()) append(" ")
                                    append(meal.unit)
                                }
                            }
                            if (qtyDisplay.isNotBlank()) {
                                Text(
                                    text = "Portion: $qtyDisplay",
                                    fontSize = 13.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            if (meal.preparationNotes.isNotBlank()) {
                                Text(
                                    text = "Preparation: ${meal.preparationNotes}",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            if (meal.additionalNotes.isNotBlank()) {
                                Text(
                                    text = "Notes: ${meal.additionalNotes}",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }

            // 3. Actions
            if (isDraft && !patientId.isNullOrBlank()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    OutlinedButton(
                        onClick = { viewModel.saveDraftRecommendation(patientId) },
                        enabled = !viewModel.isSavingRecommendation,
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Save Draft")
                    }
                    Button(
                        onClick = {
                            val validation = viewModel.validateRecommendationForm(requireMeals = true)
                            if (validation != null) {
                                viewModel.submitRecommendation(patientId)
                            } else {
                                showSubmitConfirmDialog = true
                            }
                        },
                        enabled = !viewModel.isSavingRecommendation,
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Submit Plan")
                    }
                }
            } else if (!isDraft) {
                OutlinedButton(
                    onClick = { viewModel.startNewRecommendation() },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text("Create New Revision")
                }
            }

            Spacer(modifier = Modifier.height(24.dp))
        }
    }

    if (showMealDialog) {
        MealEntryDialog(
            initialMeal = mealDraftInDialog,
            isEditing = editingMealIndex != null,
            onDismiss = { showMealDialog = false },
            onSave = { savedMeal ->
                val idx = editingMealIndex
                if (idx == null) {
                    viewModel.addMealToDraft(savedMeal)
                } else {
                    viewModel.updateMealInDraft(idx, savedMeal)
                }
                showMealDialog = false
            }
        )
    }

    if (showSubmitConfirmDialog && !patientId.isNullOrBlank()) {
        AlertDialog(
            onDismissRequest = { showSubmitConfirmDialog = false },
            title = { Text("Submit Dietary Recommendation?") },
            text = {
                Text(
                    "Once submitted, this recommendation becomes immutable and cannot be edited. " +
                        "Future changes will require creating a new recommendation."
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        showSubmitConfirmDialog = false
                        viewModel.submitRecommendation(patientId)
                    }
                ) {
                    Text("Submit")
                }
            },
            dismissButton = {
                TextButton(onClick = { showSubmitConfirmDialog = false }) {
                    Text("Cancel")
                }
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun MealEntryDialog(
    initialMeal: DoctorEditableMeal,
    isEditing: Boolean,
    onDismiss: () -> Unit,
    onSave: (DoctorEditableMeal) -> Unit
) {
    var mealType by remember { mutableStateOf(initialMeal.mealType) }
    var mealTime by remember { mutableStateOf(initialMeal.mealTime) }
    var foodName by remember { mutableStateOf(initialMeal.foodName) }
    var quantityText by remember { mutableStateOf(initialMeal.quantityText) }
    var unit by remember { mutableStateOf(initialMeal.unit) }
    var preparationNotes by remember { mutableStateOf(initialMeal.preparationNotes) }
    var additionalNotes by remember { mutableStateOf(initialMeal.additionalNotes) }
    var dropdownExpanded by remember { mutableStateOf(false) }
    var dialogError by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (isEditing) "Edit Meal Entry" else "Add Meal Entry") },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                dialogError?.let { err ->
                    Text(
                        text = err,
                        color = MaterialTheme.colorScheme.error,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }

                ExposedDropdownMenuBox(
                    expanded = dropdownExpanded,
                    onExpandedChange = { dropdownExpanded = !dropdownExpanded }
                ) {
                    OutlinedTextField(
                        value = mealType,
                        onValueChange = {},
                        readOnly = true,
                        label = { Text("Meal Type *") },
                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = dropdownExpanded) },
                        modifier = Modifier
                            .menuAnchor()
                            .fillMaxWidth()
                    )
                    ExposedDropdownMenu(
                        expanded = dropdownExpanded,
                        onDismissRequest = { dropdownExpanded = false }
                    ) {
                        DOCTOR_MEAL_TYPES.forEach { option ->
                            DropdownMenuItem(
                                text = { Text(option) },
                                onClick = {
                                    mealType = option
                                    dropdownExpanded = false
                                }
                            )
                        }
                    }
                }

                OutlinedTextField(
                    value = mealTime,
                    onValueChange = { mealTime = it },
                    label = { Text("Meal Timing") },
                    placeholder = { Text("e.g., 08:00 AM") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                OutlinedTextField(
                    value = foodName,
                    onValueChange = {
                        foodName = it
                        dialogError = null
                    },
                    label = { Text("Food Name *") },
                    placeholder = { Text("e.g., Vegetable Oats Porridge") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = quantityText,
                        onValueChange = {
                            quantityText = it
                            dialogError = null
                        },
                        label = { Text("Quantity") },
                        placeholder = { Text("1.5") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        singleLine = true,
                        modifier = Modifier.weight(1f)
                    )
                    OutlinedTextField(
                        value = unit,
                        onValueChange = { unit = it },
                        label = { Text("Unit") },
                        placeholder = { Text("bowl / g") },
                        singleLine = true,
                        modifier = Modifier.weight(1f)
                    )
                }

                OutlinedTextField(
                    value = preparationNotes,
                    onValueChange = { preparationNotes = it },
                    label = { Text("Preparation Notes") },
                    placeholder = { Text("e.g., Steamed, low oil") },
                    minLines = 2,
                    maxLines = 3,
                    modifier = Modifier.fillMaxWidth()
                )

                OutlinedTextField(
                    value = additionalNotes,
                    onValueChange = { additionalNotes = it },
                    label = { Text("Additional Notes") },
                    minLines = 1,
                    maxLines = 3,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    if (foodName.trim().isEmpty()) {
                        dialogError = "Food name is required."
                        return@Button
                    }
                    val qty = quantityText.trim()
                    if (qty.isNotEmpty()) {
                        val parsed = qty.toDoubleOrNull()
                        if (parsed == null || parsed <= 0.0) {
                            dialogError = "Quantity must be a positive number."
                            return@Button
                        }
                    }
                    onSave(
                        initialMeal.copy(
                            mealType = mealType,
                            mealTime = mealTime.trim(),
                            foodName = foodName.trim(),
                            quantityText = qty,
                            unit = unit.trim(),
                            preparationNotes = preparationNotes.trim(),
                            additionalNotes = additionalNotes.trim()
                        )
                    )
                }
            ) {
                Text(if (isEditing) "Update" else "Add")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel")
            }
        }
    )
}
