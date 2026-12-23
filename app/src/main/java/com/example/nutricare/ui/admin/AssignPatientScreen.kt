package com.example.nutricare.ui.admin

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AssignPatientScreen(
    viewModel: AssignmentViewModel,
    preselectedDoctorId: String? = null,
    preselectedPatientId: String? = null,
    onNavigateBack: () -> Unit
) {
    val state by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }

    var doctorId by remember(preselectedDoctorId) { mutableStateOf(preselectedDoctorId) }
    var patientId by remember(preselectedPatientId) { mutableStateOf(preselectedPatientId) }
    var patientSearch by remember { mutableStateOf("") }
    var showConfirmDialog by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.loadOverviewAndDoctors()
        viewModel.loadPatients(search = "", filter = "all")
    }

    LaunchedEffect(state.successMessage) {
        state.successMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.clearMessages()
        }
    }

    val selectedDoctor = state.approvedDoctors.firstOrNull { it.doctorId == doctorId }
    val selectedPatient = state.patients.firstOrNull { it.patientId == patientId }

    if (showConfirmDialog && selectedDoctor != null && selectedPatient != null) {
        AlertDialog(
            onDismissRequest = { showConfirmDialog = false },
            title = { Text("Confirm Assignment", color = DarkGreen, fontWeight = FontWeight.Bold) },
            text = {
                Text(
                    "Are you sure you want to assign ${selectedPatient.fullName ?: "this patient"} " +
                        "to ${selectedDoctor.fullName ?: "the selected doctor"}?"
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        showConfirmDialog = false
                        viewModel.assignPatient(selectedDoctor.doctorId, selectedPatient.patientId)
                    },
                    enabled = !state.isSubmitting,
                    colors = ButtonDefaults.buttonColors(containerColor = DarkGreen)
                ) {
                    Text("Confirm Assignment", color = Color.White)
                }
            },
            dismissButton = {
                TextButton(onClick = { showConfirmDialog = false }) {
                    Text("Cancel", color = Color.Gray)
                }
            }
        )
    }

    Scaffold(
        containerColor = LightGreenBg,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            TopAppBar(
                title = { Text("Assign Patient to Doctor", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        }
    ) { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (state.isLoading || state.isSubmitting) {
                item { LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen) }
            }

            state.errorMessage?.let { err ->
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text(err, color = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.padding(14.dp))
                    }
                }
            }

            item {
                Text("Step 1 — Select Approved Doctor", fontWeight = FontWeight.Bold, fontSize = 15.sp, color = DarkGreen)
            }
            items(state.approvedDoctors, key = { "doc-${it.doctorId}" }) { doc ->
                val selected = doc.doctorId == doctorId
                Card(
                    modifier = Modifier.fillMaxWidth().clickable { doctorId = doc.doctorId },
                    colors = CardDefaults.cardColors(containerColor = if (selected) Color(0xFFE8F5E9) else Color.White),
                    border = if (selected) BorderStroke(2.dp, DarkGreen) else null,
                    shape = RoundedCornerShape(14.dp)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text(doc.fullName ?: "Doctor", fontWeight = FontWeight.Bold, color = DarkGreen)
                        Text("${doc.specialization ?: "General"} • Assigned: ${doc.activePatientCount}", fontSize = 12.sp, color = Color.DarkGray)
                    }
                }
            }

            item {
                Spacer(modifier = Modifier.height(6.dp))
                Text("Step 2 — Search & Select Active Patient", fontWeight = FontWeight.Bold, fontSize = 15.sp, color = DarkGreen)
                Spacer(modifier = Modifier.height(6.dp))
                OutlinedTextField(
                    value = patientSearch,
                    onValueChange = {
                        patientSearch = it
                        viewModel.loadPatients(search = it, filter = "all")
                    },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Search patient by name or ID") },
                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = "Search", tint = DarkGreen) },
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp)
                )
            }
            items(state.patients, key = { "pat-${it.patientId}" }) { pat ->
                val selected = pat.patientId == patientId
                Card(
                    modifier = Modifier.fillMaxWidth().clickable { patientId = pat.patientId },
                    colors = CardDefaults.cardColors(containerColor = if (selected) Color(0xFFE8F5E9) else Color.White),
                    border = if (selected) BorderStroke(2.dp, DarkGreen) else null,
                    shape = RoundedCornerShape(14.dp)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text(pat.fullName ?: "Patient", fontWeight = FontWeight.Bold, color = DarkGreen)
                        Text("ID: ${pat.patientId.take(8)}… • ${pat.assignmentStatus.uppercase()}", fontSize = 12.sp, color = Color.DarkGray)
                    }
                }
            }

            if (selectedDoctor != null && selectedPatient != null) {
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = Color.White),
                        shape = RoundedCornerShape(16.dp)
                    ) {
                        Column(modifier = Modifier.padding(16.dp)) {
                            Text("Step 3 — Confirm Details", fontWeight = FontWeight.Bold, color = DarkGreen)
                            Spacer(modifier = Modifier.height(6.dp))
                            Text("Doctor: ${selectedDoctor.fullName} (${selectedDoctor.specialization ?: "N/A"})", fontSize = 13.sp)
                            Text("Patient: ${selectedPatient.fullName} (${selectedPatient.patientId.take(8)}…)", fontSize = 13.sp)
                            Text("Current Status: ${selectedPatient.assignmentStatus.uppercase()}", fontSize = 13.sp, color = Color.DarkGray)
                            Spacer(modifier = Modifier.height(12.dp))
                            Button(
                                onClick = { showConfirmDialog = true },
                                enabled = !state.isSubmitting,
                                modifier = Modifier.fillMaxWidth().height(50.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                                shape = RoundedCornerShape(25.dp)
                            ) {
                                Text("Confirm Assignment", color = Color.White, fontWeight = FontWeight.Bold)
                            }
                        }
                    }
                }
            }
            item { Spacer(modifier = Modifier.height(24.dp)) }
        }
    }
}
