package com.example.nutricare.data.local

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

interface KeyValueStore {
    fun getString(key: String): String?
    fun putString(key: String, value: String)
    fun clear()
}

interface TokenCipher {
    fun encrypt(plainText: String): String
    fun decrypt(cipherText: String): String
}

private class SharedPreferencesStore(
    private val prefs: SharedPreferences
) : KeyValueStore {
    override fun getString(key: String): String? = prefs.getString(key, null)

    override fun putString(key: String, value: String) {
        prefs.edit().putString(key, value).apply()
    }

    override fun clear() {
        prefs.edit().clear().apply()
    }
}

private class AndroidKeystoreTokenCipher : TokenCipher {
    private val keyAlias = "nutricare_session_token_key"
    private val transformation = "AES/GCM/NoPadding"
    private val gcmTagLengthBits = 128

    private fun getOrCreateSecretKey(): SecretKey {
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val existingKey = keyStore.getKey(keyAlias, null) as? SecretKey
        if (existingKey != null) return existingKey

        val keyGenerator = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES,
            "AndroidKeyStore"
        )
        val spec = KeyGenParameterSpec.Builder(
            keyAlias,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        )
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build()
        keyGenerator.init(spec)
        return keyGenerator.generateKey()
    }

    override fun encrypt(plainText: String): String {
        val cipher = Cipher.getInstance(transformation)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateSecretKey())
        val iv = cipher.iv
        val encrypted = cipher.doFinal(plainText.toByteArray(Charsets.UTF_8))
        val ivB64 = Base64.encodeToString(iv, Base64.NO_WRAP)
        val encB64 = Base64.encodeToString(encrypted, Base64.NO_WRAP)
        return "$ivB64:$encB64"
    }

    override fun decrypt(cipherText: String): String {
        val parts = cipherText.split(":")
        require(parts.size == 2) { "Invalid encrypted token format" }
        val iv = Base64.decode(parts[0], Base64.NO_WRAP)
        val encrypted = Base64.decode(parts[1], Base64.NO_WRAP)
        val cipher = Cipher.getInstance(transformation)
        cipher.init(
            Cipher.DECRYPT_MODE,
            getOrCreateSecretKey(),
            GCMParameterSpec(gcmTagLengthBits, iv)
        )
        return String(cipher.doFinal(encrypted), Charsets.UTF_8)
    }
}

class SessionManager internal constructor(
    private val store: KeyValueStore,
    private val cipher: TokenCipher
) {
    constructor(context: Context) : this(
        store = SharedPreferencesStore(
            context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        ),
        cipher = AndroidKeystoreTokenCipher()
    )

    @Synchronized
    fun saveSession(patientId: String, accessToken: String, role: String = "patient") {
        val encryptedToken = cipher.encrypt(accessToken)
        store.putString(KEY_PATIENT_ID, patientId)
        store.putString(KEY_ENCRYPTED_TOKEN, encryptedToken)
        store.putString(KEY_ROLE, role)
    }

    @Synchronized
    fun getRole(): String? {
        return store.getString(KEY_ROLE)?.takeIf { it.isNotBlank() }
    }

    @Synchronized
    fun getPatientId(): String? {
        return store.getString(KEY_PATIENT_ID)?.takeIf { it.isNotBlank() }
    }

    @Synchronized
    fun getAccessToken(): String? {
        val encrypted = store.getString(KEY_ENCRYPTED_TOKEN) ?: return null
        return try {
            cipher.decrypt(encrypted).takeIf { it.isNotBlank() }
        } catch (_: Exception) {
            null
        }
    }

    @Synchronized
    fun hasValidSession(): Boolean {
        return getPatientId() != null && getAccessToken() != null
    }

    @Synchronized
    fun clearSession() {
        store.clear()
    }

    companion object {
        private const val PREFS_NAME = "nutricare_secure_session"
        private const val KEY_PATIENT_ID = "patient_id"
        private const val KEY_ENCRYPTED_TOKEN = "encrypted_access_token"
        private const val KEY_ROLE = "session_role"
    }
}
