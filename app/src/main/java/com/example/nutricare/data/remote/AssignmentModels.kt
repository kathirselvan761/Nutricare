package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName

data class AdminPatientListItem(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("is_active") val isActive: Boolean = true,
    @SerializedName("assignment_status") val assignmentStatus: String = "unassigned",
    @SerializedName("assigned_doctor_names") val assignedDoctorNames: List<String> = emptyList(),
    @SerializedName("active_assignment_count") val activeAssignmentCount: Int = 0
)

data class AdminPatientListResponse(
    @SerializedName("items") val items: List<AdminPatientListItem> = emptyList(),
    @SerializedName("total") val total: Int = 0,
    @SerializedName("page") val page: Int = 1,
    @SerializedName("page_size") val pageSize: Int = 20
)

data class AssignmentCreateRequest(
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("patient_id") val patientId: String
)

data class AssignmentCreateResponse(
    @SerializedName("assignment_id") val assignmentId: String,
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("status") val status: String
)

data class AssignmentDetailItem(
    @SerializedName("assignment_id") val assignmentId: String,
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("doctor_name") val doctorName: String? = null,
    @SerializedName("doctor_specialization") val doctorSpecialization: String? = null,
    @SerializedName("doctor_verification_status") val doctorVerificationStatus: String? = null,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("patient_name") val patientName: String? = null,
    @SerializedName("patient_email") val patientEmail: String? = null,
    @SerializedName("assigned_at") val assignedAt: String? = null,
    @SerializedName("status") val status: String
)

data class AssignmentListResponse(
    @SerializedName("items") val items: List<AssignmentDetailItem> = emptyList(),
    @SerializedName("total") val total: Int = 0,
    @SerializedName("page") val page: Int = 1,
    @SerializedName("page_size") val pageSize: Int = 20
)

data class AssignmentReassignRequest(
    @SerializedName("new_doctor_id") val newDoctorId: String
)

data class AssignmentReassignResponse(
    @SerializedName("previous_assignment_id") val previousAssignmentId: String,
    @SerializedName("previous_status") val previousStatus: String,
    @SerializedName("assignment_id") val assignmentId: String,
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("status") val status: String
)

data class DoctorAssignedPatientsResponse(
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("active_patient_count") val activePatientCount: Int = 0,
    @SerializedName("patients") val patients: List<AdminPatientListItem> = emptyList()
)

data class PatientAssignedDoctorItem(
    @SerializedName("assignment_id") val assignmentId: String,
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("doctor_name") val doctorName: String? = null,
    @SerializedName("qualification") val qualification: String? = null,
    @SerializedName("specialization") val specialization: String? = null,
    @SerializedName("verification_status") val verificationStatus: String = "approved",
    @SerializedName("assigned_at") val assignedAt: String? = null,
    @SerializedName("status") val status: String = "active"
)

data class PatientAssignedDoctorsResponse(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("doctors") val doctors: List<PatientAssignedDoctorItem> = emptyList()
)
