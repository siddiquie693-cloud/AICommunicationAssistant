package com.niraai.app.nativebridge

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.Signature

object NiraDeviceKeyManager {

    private const val KEY_ALIAS = "nira_device_identity"
    private const val ANDROID_KEYSTORE = "AndroidKeyStore"

    private fun getKeyStore(): KeyStore {
        return KeyStore.getInstance(ANDROID_KEYSTORE).apply {
            load(null)
        }
    }

    @Synchronized
    fun generateKeyPair(): String {
        val keyStore = getKeyStore()

        if (!keyStore.containsAlias(KEY_ALIAS)) {
            val generator = KeyPairGenerator.getInstance(
                KeyProperties.KEY_ALGORITHM_EC,
                ANDROID_KEYSTORE
            )

            val specification = KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_SIGN
            )
                .setAlgorithmParameterSpec(
                    java.security.spec.ECGenParameterSpec("secp256r1")
                )
                .setDigests(KeyProperties.DIGEST_SHA256)
                .setUserAuthenticationRequired(false)
                .build()

            generator.initialize(specification)
            generator.generateKeyPair()
        }

        return getPublicKey()
    }

    @Synchronized
    fun getPublicKey(): String {
        val keyStore = getKeyStore()

        val certificate = keyStore.getCertificate(KEY_ALIAS)
            ?: throw IllegalStateException(
                "NIRA device key is not registered."
            )

        return Base64.encodeToString(
            certificate.publicKey.encoded,
            Base64.NO_WRAP
        )
    }

    @Synchronized
    fun signChallenge(challenge: String): String {
        require(challenge.isNotBlank()) {
            "Challenge cannot be empty."
        }

        val keyStore = getKeyStore()

        val privateKey = keyStore.getKey(
            KEY_ALIAS,
            null
        ) as? java.security.PrivateKey
            ?: throw IllegalStateException(
                "NIRA device private key is unavailable."
            )

        val signer = Signature.getInstance("SHA256withECDSA")

        signer.initSign(privateKey)
        signer.update(challenge.toByteArray(Charsets.UTF_8))

        return Base64.encodeToString(
            signer.sign(),
            Base64.NO_WRAP
        )
    }

    fun hasKeyPair(): Boolean {
        return getKeyStore().containsAlias(KEY_ALIAS)
    }

    @Synchronized
    fun verifyChallenge(
        challenge: String,
        signature: String
    ): Boolean {
        require(challenge.isNotBlank()) {
            "Challenge cannot be empty."
        }

        require(signature.isNotBlank()) {
            "Signature cannot be empty."
        }

        val publicKey = getKeyStore()
            .getCertificate(KEY_ALIAS)
            ?.publicKey
            ?: throw IllegalStateException(
                "NIRA device public key is unavailable."
            )

        val decodedSignature = try {
            Base64.decode(signature, Base64.DEFAULT)
        } catch (error: IllegalArgumentException) {
            return false
        }

        return try {
            val verifier = Signature.getInstance("SHA256withECDSA")

            verifier.initVerify(publicKey)
            verifier.update(challenge.toByteArray(Charsets.UTF_8))

            verifier.verify(decodedSignature)
        } catch (error: Exception) {
            false
        }
    }
}