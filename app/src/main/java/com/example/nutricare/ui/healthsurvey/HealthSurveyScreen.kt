package com.example.nutricare.ui.healthsurvey

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.List
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HealthSurveyScreen(
    viewModel: HealthSurveyViewModel,
    onNavigateBack: () -> Unit,
    onNavigateToHistory: () -> Unit,
    onSurveySubmitted: () -> Unit
) {
    val scrollState = rememberScrollState()

    var genderDropdownExpanded by remember { mutableStateOf(false) }
    var durationDropdownExpanded by remember { mutableStateOf(false) }
    var activityDropdownExpanded by remember { mutableStateOf(false) }
    var smokingDropdownExpanded by remember { mutableStateOf(false) }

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
        topBar = {
            TopAppBar(
                title = { Text("Health Survey Form", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(imageVector = Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = MaterialTheme.colorScheme.primary)
                    }
                },
                actions = {
                    TextButton(onClick = onNavigateToHistory) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(imageVector = Icons.Default.List, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("History", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
                        }
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) }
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
                    text = "NUTRITION & CLINICAL SUPPORT DATA",
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(12.dp))

            Text(
                text = "Patient Health Survey",
                fontSize = 28.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.primary
            )

            Spacer(modifier = Modifier.height(4.dp))

            Text(
                text = "Please fill in your current metrics and diagnosed conditions accurately.",
                fontSize = 14.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Spacer(modifier = Modifier.height(20.dp))

            // Error display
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

            // Section 1: Demographics & Metrics
            FormSectionHeader(title = "1. Basic Metrics & Demographics")

            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    // Age
                    FormLabel(text = "Age (years) *")
                    OutlinedTextField(
                        value = viewModel.ageInput,
                        onValueChange = {
                            viewModel.ageInput = it
                            viewModel.clearFieldError("age")
                        },
                        placeholder = { Text("e.g. 45") },
                        isError = viewModel.fieldErrors.containsKey("age"),
                        supportingText = viewModel.fieldErrors["age"]?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    // Gender Dropdown
                    FormLabel(text = "Gender *")
                    ExposedDropdownMenuBox(
                        expanded = genderDropdownExpanded,
                        onExpandedChange = { genderDropdownExpanded = !genderDropdownExpanded }
                    ) {
                        OutlinedTextField(
                            value = viewModel.genderInput,
                            onValueChange = {},
                            readOnly = true,
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = genderDropdownExpanded) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(),
                            shape = RoundedCornerShape(12.dp)
                        )
                        ExposedDropdownMenu(
                            expanded = genderDropdownExpanded,
                            onDismissRequest = { genderDropdownExpanded = false }
                        ) {
                            viewModel.genderOptions.forEach { option ->
                                DropdownMenuItem(
                                    text = { Text(option) },
                                    onClick = {
                                        viewModel.genderInput = option
                                        genderDropdownExpanded = false
                                    }
                                )
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Column(modifier = Modifier.weight(1f)) {
                            FormLabel(text = "Height (cm) *")
                            OutlinedTextField(
                                value = viewModel.heightInput,
                                onValueChange = {
                                    viewModel.heightInput = it
                                    viewModel.clearFieldError("height")
                                },
                                placeholder = { Text("e.g. 170") },
                                isError = viewModel.fieldErrors.containsKey("height"),
                                supportingText = viewModel.fieldErrors["height"]?.let { err ->
                                    { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                                },
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(12.dp),
                                singleLine = true
                            )
                        }

                        Column(modifier = Modifier.weight(1f)) {
                            FormLabel(text = "Weight (kg) *")
                            OutlinedTextField(
                                value = viewModel.weightInput,
                                onValueChange = {
                                    viewModel.weightInput = it
                                    viewModel.clearFieldError("weight")
                                },
                                placeholder = { Text("e.g. 70") },
                                isError = viewModel.fieldErrors.containsKey("weight"),
                                supportingText = viewModel.fieldErrors["weight"]?.let { err ->
                                    { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                                },
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(12.dp),
                                singleLine = true
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    // Waist (optional)
                    FormLabel(text = "Waist Circumference (cm) (Optional)")
                    OutlinedTextField(
                        value = viewModel.waistInput,
                        onValueChange = {
                            viewModel.waistInput = it
                            viewModel.clearFieldError("waist")
                        },
                        placeholder = { Text("e.g. 85") },
                        isError = viewModel.fieldErrors.containsKey("waist"),
                        supportingText = viewModel.fieldErrors["waist"]?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 2: Diagnosed Diseases & Duration
            FormSectionHeader(title = "2. Diagnosed Conditions & History")

            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Select Diagnosed Diseases / Conditions *")
                    Spacer(modifier = Modifier.height(4.dp))

                    viewModel.availableDiseases.forEach { disease ->
                        val isSelected = viewModel.selectedDiseases.contains(disease)
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { viewModel.toggleDisease(disease) }
                                .padding(vertical = 8.dp, horizontal = 4.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Checkbox(
                                checked = isSelected,
                                onCheckedChange = { viewModel.toggleDisease(disease) },
                                colors = CheckboxDefaults.colors(
                                    checkedColor = MaterialTheme.colorScheme.primary,
                                    checkmarkColor = MaterialTheme.colorScheme.onPrimary
                                )
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(text = disease, fontSize = 15.sp, color = MaterialTheme.colorScheme.onSurface, fontWeight = FontWeight.Medium)
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    // Disease Duration
                    FormLabel(text = "Condition / Disease Duration")
                    ExposedDropdownMenuBox(
                        expanded = durationDropdownExpanded,
                        onExpandedChange = { durationDropdownExpanded = !durationDropdownExpanded }
                    ) {
                        OutlinedTextField(
                            value = viewModel.diseaseDurationInput,
                            onValueChange = {},
                            readOnly = true,
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = durationDropdownExpanded) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(),
                            shape = RoundedCornerShape(12.dp)
                        )
                        ExposedDropdownMenu(
                            expanded = durationDropdownExpanded,
                            onDismissRequest = { durationDropdownExpanded = false }
                        ) {
                            viewModel.diseaseDurationOptions.forEach { option ->
                                DropdownMenuItem(
                                    text = { Text(option) },
                                    onClick = {
                                        viewModel.diseaseDurationInput = option
                                        durationDropdownExpanded = false
                                    }
                                )
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 3: Medications & Family History
            FormSectionHeader(title = "3. Medications & Medical History")

            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Current Medications")
                    OutlinedTextField(
                        value = viewModel.medicationsInput,
                        onValueChange = { viewModel.medicationsInput = it },
                        placeholder = { Text("e.g. Metformin 500mg daily, Amlodipine 5mg") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        minLines = 2
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Family Medical History")
                    OutlinedTextField(
                        value = viewModel.familyHistoryInput,
                        onValueChange = { viewModel.familyHistoryInput = it },
                        placeholder = { Text("e.g. Father had Type 2 Diabetes, Mother had Hypertension") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        minLines = 2
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            // Section 4: Physical Activity & Lifestyle
            FormSectionHeader(title = "4. Lifestyle & Activity Level")

            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Physical Activity Level *")
                    ExposedDropdownMenuBox(
                        expanded = activityDropdownExpanded,
                        onExpandedChange = { activityDropdownExpanded = !activityDropdownExpanded }
                    ) {
                        OutlinedTextField(
                            value = viewModel.activityLevelInput,
                            onValueChange = {},
                            readOnly = true,
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = activityDropdownExpanded) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(),
                            shape = RoundedCornerShape(12.dp)
                        )
                        ExposedDropdownMenu(
                            expanded = activityDropdownExpanded,
                            onDismissRequest = { activityDropdownExpanded = false }
                        ) {
                            viewModel.activityLevelOptions.forEach { option ->
                                DropdownMenuItem(
                                    text = { Text(option) },
                                    onClick = {
                                        viewModel.activityLevelInput = option
                                        activityDropdownExpanded = false
                                    }
                                )
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Smoking Status *")
                    ExposedDropdownMenuBox(
                        expanded = smokingDropdownExpanded,
                        onExpandedChange = { smokingDropdownExpanded = !smokingDropdownExpanded }
                    ) {
                        OutlinedTextField(
                            value = viewModel.smokingStatusInput,
                            onValueChange = {},
                            readOnly = true,
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = smokingDropdownExpanded) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(),
                            shape = RoundedCornerShape(12.dp)
                        )
                        ExposedDropdownMenu(
                            expanded = smokingDropdownExpanded,
                            onDismissRequest = { smokingDropdownExpanded = false }
                        ) {
                            viewModel.smokingStatusOptions.forEach { option ->
                                DropdownMenuItem(
                                    text = { Text(option) },
                                    onClick = {
                                        viewModel.smokingStatusInput = option
                                        smokingDropdownExpanded = false
                                    }
                                )
                            }
                        }
                    }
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
                        text = "NutriCare AI is a nutrition decision support system. It does not provide medical diagnoses or replace physician consultations.",
                        fontSize = 12.sp,
                        color = semantic.onWarningContainer,
                        lineHeight = 16.sp
                    )
                }
            }

            Spacer(modifier = Modifier.height(24.dp))

            // Submit Button
            Button(
                onClick = { viewModel.submitSurvey(onSurveySubmitted) },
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
                    CircularProgressIndicator(color = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(24.dp))
                } else {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(imageVector = Icons.Default.Check, contentDescription = null)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            if (viewModel.hasExistingSurvey) "Update Health Survey" else "Submit Health Survey",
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

@Composable
fun FormSectionHeader(title: String) {
    Text(
        text = title,
        fontSize = 16.sp,
        fontWeight = FontWeight.Bold,
        color = MaterialTheme.colorScheme.primary,
        modifier = Modifier.padding(bottom = 8.dp)
    )
}

@Composable
fun FormCard(content: @Composable () -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface,
            contentColor = MaterialTheme.colorScheme.onSurface
        ),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        content()
    }
}

@Composable
fun FormLabel(text: String) {
    Text(
        text = text,
        fontSize = 13.sp,
        fontWeight = FontWeight.SemiBold,
        color = MaterialTheme.colorScheme.onSurface,
        modifier = Modifier.padding(bottom = 4.dp)
    )
}
