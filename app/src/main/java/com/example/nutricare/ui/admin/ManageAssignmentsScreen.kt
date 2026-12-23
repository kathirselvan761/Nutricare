package com.example.nutricare.ui.admin

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.data.remote.AssignmentDetailItem

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ManageAssignmentsScreen(
    viewModel: AssignmentViewModel,
    filterDoctorId: String? = null,
    onNavigateBack: () -> Unit
) {
    val state by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }
    var statusFilter by remember { mutableStateOf("active") }
    var reassignTarget by remember { mutableStateOf<AssignmentDetailItem?>(null) }

    LaunchedEffect(statusFilter, filterDoctorId) {
        viewModel.loadOverviewAndDoctors()
        viewModel.loadAssignments(status = statusFilter, doctorId = filterDoctorId)
    }

    LaunchedEffect(state.successMessage) {
        state.successMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.clearMessages()
        }
    }

    reassignTarget?.let { target ->
        val candidates = state.approvedDoctors.filter { it.doctorId != target.doctorId }
        AlertDialog(
            onDismissRequest = { reassignTarget = null },
            title = { Text("Reassign Patient", color = DarkGreen, fontWeight = FontWeight.Bold) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Select a new approved doctor for ${target.patientName ?: "this patient"}:", fontSize = 13.sp)
                    if (candidates.isEmpty()) {
                        Text("No other approved doctors available.", color = Color.Gray, fontSize = 13.sp)
                    } else {
                        candidates.take(6).forEach { doc ->
                            OutlinedButton(
                                onClick = {
                                    reassignTarget = null
                                    viewModel.reassignPatient(target.assignmentId, doc.doctorId)
                                },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Text("${doc.fullName ?: "Doctor"} • ${doc.specialization ?: ""}", color = DarkGreen, fontSize = 12.sp)
                            }
                        }
                    }
                }
            },
            confirmButton = {},
            dismissButton = {
                TextButton(onClick = { reassignTarget = null }) { Text("Cancel", color = Color.Gray) }
            }
        )
    }

    Scaffold(
        containerColor = LightGreenBg,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            TopAppBar(
                title = { Text("Manage Assignments", color = DarkGreen, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = DarkGreen)
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.loadAssignments(status = statusFilter, doctorId = filterDoctorId) }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = DarkGreen)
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
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("active" to "Active", "inactive" to "History", "all" to "All").forEach { (key, label) ->
                        FilterChip(
                            selected = statusFilter == key,
                            onClick = { statusFilter = key },
                            label = { Text(label) }
                        )
                    }
                }
            }

            if (state.isLoading || state.isSubmitting) {
                item { LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = DarkGreen) }
            }

            if (!state.isLoading && state.assignments.isEmpty()) {
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = Color.White),
                        shape = RoundedCornerShape(16.dp)
                    ) {
                        Box(modifier = Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                            Text("No assignments found.", color = Color.Gray)
                        }
                    }
                }
            } else {
                items(state.assignments, key = { it.assignmentId }) { item ->
                    val isActive = item.status == "active"
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = Color.White),
                        shape = RoundedCornerShape(16.dp),
                        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
                    ) {
                        Column(modifier = Modifier.padding(16.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(item.patientName ?: "Patient", fontWeight = FontWeight.Bold, color = DarkGreen, fontSize = 15.sp)
                                Surface(
                                    color = if (isActive) Color(0xFFE8F5E9) else Color(0xFFEEEEEE),
                                    shape = RoundedCornerShape(10.dp)
                                ) {
                                    Text(
                                        item.status.uppercase(),
                                        color = if (isActive) Color(0xFF2E7D32) else Color.Gray,
                                        fontSize = 10.sp,
                                        fontWeight = FontWeight.Bold,
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                                    )
                                }
                            }
                            Spacer(modifier = Modifier.height(4.dp))
                            Text("Doctor: ${item.doctorName ?: "Doctor"} (${item.doctorSpecialization ?: "N/A"})", fontSize = 13.sp, color = Color.DarkGray)
                            item.assignedAt?.let {
                                Text("Assigned: ${it.take(10)}", fontSize = 12.sp, color = Color.Gray)
                            }
                            if (isActive) {
                                Spacer(modifier = Modifier.height(10.dp))
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Button(
                                        onClick = { reassignTarget = item },
                                        enabled = !state.isSubmitting,
                                        colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                                        shape = RoundedCornerShape(10.dp)
                                    ) {
                                        Text("Reassign", color = Color.White, fontSize = 12.sp)
                                    }
                                    OutlinedButton(
                                        onClick = { viewModel.unassignPatient(item.assignmentId) },
                                        enabled = !state.isSubmitting,
                                        shape = RoundedCornerShape(10.dp)
                                    ) {
                                        Text("Unassign", color = Color(0xFFC62828), fontSize = 12.sp)
                                    }
                                }
                            }
                        }
                    }
                }
            }
            item { Spacer(modifier = Modifier.height(24.dp)) }
        }
    }
}
