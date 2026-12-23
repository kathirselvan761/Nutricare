package com.example.nutricare.data

import com.example.nutricare.data.remote.AdminApiService
import com.example.nutricare.data.remote.AdminPatientListResponse
import com.example.nutricare.data.remote.AssignmentCreateRequest
import com.example.nutricare.data.remote.AssignmentCreateResponse
import com.example.nutricare.data.remote.AssignmentListResponse
import com.example.nutricare.data.remote.AssignmentReassignRequest
import com.example.nutricare.data.remote.AssignmentReassignResponse
import com.example.nutricare.data.remote.DoctorAssignedPatientsResponse
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.PatientAssignedDoctorsResponse
import com.google.gson.JsonParser
import retrofit2.Response

class AssignmentRepository(
    private val adminApiService: AdminApiService,
    private val patientApiService: PatientApiService
) {
    suspend fun getPatients(
        search: String? = null,
        filter: String = "all",
        page: Int = 1,
        pageSize: Int = 50
    ): Result<AdminPatientListResponse> = execute {
        adminApiService.getPatients(
            search = search?.trim()?.ifBlank { null },
            filter = filter,
            page = page,
            pageSize = pageSize
        )
    }

    suspend fun getAssignments(
        status: String = "all",
        doctorId: String? = null,
        patientId: String? = null,
        search: String? = null,
        page: Int = 1,
        pageSize: Int = 50
    ): Result<AssignmentListResponse> = execute {
        adminApiService.getAssignments(
            status = status,
            doctorId = doctorId,
            patientId = patientId,
            search = search?.trim()?.ifBlank { null },
            page = page,
            pageSize = pageSize
        )
    }

    suspend fun getDoctorAssignedPatients(doctorId: String): Result<DoctorAssignedPatientsResponse> =
        execute { adminApiService.getDoctorAssignedPatients(doctorId) }

    suspend fun assignPatient(doctorId: String, patientId: String): Result<AssignmentCreateResponse> =
        execute { adminApiService.assignPatient(AssignmentCreateRequest(doctorId, patientId)) }

    suspend fun reassignPatient(
        assignmentId: String,
        newDoctorId: String
    ): Result<AssignmentReassignResponse> =
        execute { adminApiService.reassignPatient(assignmentId, AssignmentReassignRequest(newDoctorId)) }

    suspend fun unassignPatient(assignmentId: String): Result<AssignmentCreateResponse> =
        execute { adminApiService.unassignPatient(assignmentId) }

    suspend fun getMyAssignedDoctors(): Result<PatientAssignedDoctorsResponse> =
        execute { patientApiService.getMyAssignedDoctors() }

    private suspend fun <T> execute(call: suspend () -> Response<T>): Result<T> {
        return try {
            val response = call()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) Result.success(body)
                else Result.failure(Exception("Empty response from server (HTTP ${response.code()})."))
            } else {
                val raw = try { response.errorBody()?.string() } catch (_: Exception) { null }
                val detail = try {
                    if (!raw.isNullOrBlank()) {
                        JsonParser.parseString(raw).asJsonObject.get("detail")?.takeIf { it.isJsonPrimitive }?.asString
                    } else null
                } catch (_: Exception) { null }
                Result.failure(ApiException(response.code(), detail ?: "Request failed (HTTP ${response.code()})."))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
}
