package com.example.nutricare.ui.dietsurvey

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Info
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormLabel
import com.example.nutricare.ui.healthsurvey.FormSectionHeader

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun DietSurveyScreen(
    viewModel: DietSurveyViewModel,
    onNavigateBack: () -> Unit,
    onSurveySubmitted: () -> Unit = {}
) {
    val scrollState = rememberScrollState()
    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(Unit) {
        viewModel.loadExistingSurvey()
    }

    LaunchedEffect(viewModel.submitSuccessMessage) {
        viewModel.submitSuccessMessage?.let { msg ->
            snackbarHostState.showSnackbar(msg)
            viewModel.clearStatusMessages()
            onSurveySubmitted()
        }
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        text = "Dietary Survey",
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
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        },
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .imePadding()
                .verticalScroll(scrollState)
                .padding(horizontal = 20.dp)
        ) {
            Spacer(modifier = Modifier.height(8.dp))

            if (viewModel.isLoadingSurvey) {
                LinearProgressIndicator(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.primary
                )
                Spacer(modifier = Modifier.height(12.dp))
            }

            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                shape = RoundedCornerShape(16.dp)
            ) {
                Text(
                    text = "NUTRITION & DIETARY HABITS",
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(12.dp))

            Text(
                text = "Your Dietary Profile",
                fontSize = 28.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.primary
            )

            Spacer(modifier = Modifier.height(4.dp))

            Text(
                text = "Share your food preferences, allergies, meal patterns, and daily habits for tailored nutrition guidance.",
                fontSize = 14.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Spacer(modifier = Modifier.height(20.dp))

            // Section 1: Food Preference
            FormSectionHeader(title = "1. Food Preference *")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Select your primary diet type")
                    Spacer(modifier = Modifier.height(4.dp))
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        viewModel.foodPreferenceOptions.forEach { option ->
                            val selected = viewModel.foodPreference == option
                            FilterChip(
                                selected = selected,
                                onClick = { viewModel.selectFoodPreference(option) },
                                label = { Text(option) },
                                leadingIcon = if (selected) {
                                    {
                                        Icon(
                                            imageVector = Icons.Default.Check,
                                            contentDescription = null,
                                            modifier = Modifier.size(16.dp)
                                        )
                                    }
                                } else null,
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = MaterialTheme.colorScheme.primaryContainer,
                                    selectedLabelColor = MaterialTheme.colorScheme.onPrimaryContainer,
                                    selectedLeadingIconColor = MaterialTheme.colorScheme.onPrimaryContainer
                                )
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 2: Allergies & Dietary Restrictions
            FormSectionHeader(title = "2. Allergies & Restrictions")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Food Allergies (select all that apply)")
                    Spacer(modifier = Modifier.height(4.dp))
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        viewModel.allergyOptions.forEach { allergy ->
                            val selected = viewModel.selectedAllergies.contains(allergy)
                            FilterChip(
                                selected = selected,
                                onClick = { viewModel.toggleAllergy(allergy) },
                                label = { Text(allergy) },
                                leadingIcon = if (selected) {
                                    {
                                        Icon(
                                            imageVector = Icons.Default.Check,
                                            contentDescription = null,
                                            modifier = Modifier.size(16.dp)
                                        )
                                    }
                                } else null,
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = MaterialTheme.colorScheme.primaryContainer,
                                    selectedLabelColor = MaterialTheme.colorScheme.onPrimaryContainer,
                                    selectedLeadingIconColor = MaterialTheme.colorScheme.onPrimaryContainer
                                )
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(16.dp))

                    FormLabel(text = "Dietary Restrictions")
                    Spacer(modifier = Modifier.height(4.dp))
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        viewModel.restrictionOptions.forEach { restriction ->
                            val selected = viewModel.selectedRestrictions.contains(restriction)
                            FilterChip(
                                selected = selected,
                                onClick = { viewModel.toggleRestriction(restriction) },
                                label = { Text(restriction) },
                                leadingIcon = if (selected) {
                                    {
                                        Icon(
                                            imageVector = Icons.Default.Check,
                                            contentDescription = null,
                                            modifier = Modifier.size(16.dp)
                                        )
                                    }
                                } else null,
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = MaterialTheme.colorScheme.primaryContainer,
                                    selectedLabelColor = MaterialTheme.colorScheme.onPrimaryContainer,
                                    selectedLeadingIconColor = MaterialTheme.colorScheme.onPrimaryContainer
                                )
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 3: Daily Routine
            FormSectionHeader(title = "3. Daily Meal & Hydration Routine")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Meals per day (1 - 10)")
                    OutlinedTextField(
                        value = viewModel.mealsPerDayInput,
                        onValueChange = {
                            viewModel.mealsPerDayInput = it
                            viewModel.clearFieldError("mealsPerDay")
                        },
                        placeholder = { Text("e.g. 3") },
                        isError = viewModel.fieldErrors.containsKey("mealsPerDay"),
                        supportingText = viewModel.fieldErrors["mealsPerDay"]?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Daily Water Intake (ml)")
                    OutlinedTextField(
                        value = viewModel.waterIntakeMlInput,
                        onValueChange = {
                            viewModel.waterIntakeMlInput = it
                            viewModel.clearFieldError("waterIntake")
                        },
                        placeholder = { Text("e.g. 2500") },
                        isError = viewModel.fieldErrors.containsKey("waterIntake"),
                        supportingText = viewModel.fieldErrors["waterIntake"]?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 4: Typical Meals
            FormSectionHeader(title = "4. Typical Meals (comma-separated)")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Breakfast")
                    OutlinedTextField(
                        value = viewModel.breakfastInput,
                        onValueChange = { viewModel.breakfastInput = it },
                        placeholder = { Text("e.g. Oatmeal, Berries, Green tea") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Lunch")
                    OutlinedTextField(
                        value = viewModel.lunchInput,
                        onValueChange = { viewModel.lunchInput = it },
                        placeholder = { Text("e.g. Brown rice, Lentils, Salad") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Dinner")
                    OutlinedTextField(
                        value = viewModel.dinnerInput,
                        onValueChange = { viewModel.dinnerInput = it },
                        placeholder = { Text("e.g. Grilled vegetables, Soup") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Snacks")
                    OutlinedTextField(
                        value = viewModel.snacksInput,
                        onValueChange = { viewModel.snacksInput = it },
                        placeholder = { Text("e.g. Almonds, Apple") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 5: Food Consumption Frequencies
            FormSectionHeader(title = "5. Food Consumption")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    viewModel.consumptionCategories.forEachIndexed { index, category ->
                        if (index > 0) {
                            Spacer(modifier = Modifier.height(14.dp))
                        }
                        ConsumptionFrequencyDropdown(
                            label = category,
                            selectedValue = viewModel.foodConsumption[category] ?: "Daily",
                            options = viewModel.frequencyOptions,
                            onOptionSelected = { freq ->
                                viewModel.updateFoodConsumption(category, freq)
                            }
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 6: Additional Notes
            FormSectionHeader(title = "6. Additional Notes")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Anything else about your diet or preferences?")
                    OutlinedTextField(
                        value = viewModel.additionalNotesInput,
                        onValueChange = { viewModel.additionalNotesInput = it },
                        placeholder = { Text("e.g. Prefer warm meals in the evening, avoid spicy food...") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        minLines = 3
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Disclaimer Notice
            val semantic = LocalNutriCareSemanticColors.current
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                colors = CardDefaults.cardColors(containerColor = semantic.warningContainer)
            ) {
                Row(
                    modifier = Modifier.padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.Info,
                        contentDescription = "Notice",
                        tint = semantic.onWarningContainer,
                        modifier = Modifier.size(24.dp)
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Text(
                        text = "Your dietary survey helps NutriCare AI personalize meal guidance. It does not replace clinical dietary advice.",
                        fontSize = 12.sp,
                        color = semantic.onWarningContainer,
                        lineHeight = 16.sp
                    )
                }
            }

            Spacer(modifier = Modifier.height(16.dp))

            // Validation Error Banner (placed right above Submit button for immediate visibility)
            viewModel.submitErrorMessage?.let { err ->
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

            // Submit Button
            Button(
                onClick = { viewModel.submitSurvey() },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(56.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary
                ),
                shape = RoundedCornerShape(28.dp),
                enabled = !viewModel.isSubmitting
            ) {
                if (viewModel.isSubmitting) {
                    CircularProgressIndicator(
                        color = MaterialTheme.colorScheme.onPrimary,
                        modifier = Modifier.size(24.dp)
                    )
                } else {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = Icons.Default.Check,
                            contentDescription = null
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            text = if (viewModel.hasExistingSurvey) "Update Survey" else "Submit Survey",
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(32.dp))
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ConsumptionFrequencyDropdown(
    label: String,
    selectedValue: String,
    options: List<String>,
    onOptionSelected: (String) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }

    Column {
        FormLabel(text = label)
        ExposedDropdownMenuBox(
            expanded = expanded,
            onExpandedChange = { expanded = !expanded }
        ) {
            OutlinedTextField(
                value = selectedValue,
                onValueChange = {},
                readOnly = true,
                trailingIcon = {
                    ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded)
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .menuAnchor(),
                shape = RoundedCornerShape(12.dp)
            )
            ExposedDropdownMenu(
                expanded = expanded,
                onDismissRequest = { expanded = false }
            ) {
                options.forEach { option ->
                    DropdownMenuItem(
                        text = { Text(option) },
                        onClick = {
                            onOptionSelected(option)
                            expanded = false
                        }
                    )
                }
            }
        }
    }
}
