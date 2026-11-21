package com.example.nutricare.data

import com.example.nutricare.model.HealthSurvey
import com.google.firebase.firestore.FirebaseFirestore
import com.google.firebase.firestore.Query
import kotlinx.coroutines.tasks.await

class HealthSurveyRepository {
    private val firestore: FirebaseFirestore
        get() = FirebaseFirestore.getInstance()

    private val userRepository = UserRepository()

    suspend fun saveHealthSurvey(survey: HealthSurvey): Result<String> {
        return try {
            val docRef = firestore.collection("health_surveys").document()
            val surveyWithId = survey.copy(id = docRef.id)
            docRef.set(surveyWithId.toMap()).await()

            // Also mark survey as completed on user document
            if (survey.patientId.isNotBlank()) {
                userRepository.updateHealthSurveyStatus(survey.patientId, true)
            }

            Result.success(docRef.id)
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getSurveysByPatientId(patientId: String): Result<List<HealthSurvey>> {
        return try {
            val querySnapshot = firestore.collection("health_surveys")
                .whereEqualTo("patientId", patientId)
                .orderBy("submittedAt", Query.Direction.DESCENDING)
                .get()
                .await()

            val list = querySnapshot.documents.mapNotNull { doc ->
                doc.toObject(HealthSurvey::class.java)
            }
            Result.success(list)
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
}
