package com.vigiecam.mobile

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import android.util.Log
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Chiffrement des mots de passe avec la clé matérielle Android (Keystore).
 *
 * La clé ne quitte jamais le téléphone : le fichier de configuration ne contient
 * que des.textes chiffrés en AES-GCM.
 */
object Secrets {

    private const val TAG = "VigieCam.Secrets"
    private const val KEYSTORE = "AndroidKeyStore"
    private const val ALIAS = "vigiecam-config"
    private const val PREFIX = "v1:"
    private const val IV_BYTES = 12
    private const val TAG_BITS = 128

    private fun secretKey(): SecretKey {
        val keyStore = KeyStore.getInstance(KEYSTORE).apply { load(null) }
        (keyStore.getEntry(ALIAS, null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }

        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, KEYSTORE)
        generator.init(
            KeyGenParameterSpec.Builder(
                ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return generator.generateKey()
    }

    fun encrypt(plain: String): String {
        if (plain.isEmpty()) return ""
        return try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, secretKey())
            val encrypted = cipher.doFinal(plain.toByteArray(Charsets.UTF_8))
            val payload = Base64.encodeToString(cipher.iv, Base64.NO_WRAP) + ":" +
                Base64.encodeToString(encrypted, Base64.NO_WRAP)
            PREFIX + Base64.encodeToString(payload.toByteArray(), Base64.NO_WRAP)
        } catch (error: Exception) {
            Log.w(TAG, "chiffrement impossible", error)
            // Repli : on n'écrit jamais un mot de passe en clair, on l'oublie.
            ""
        }
    }

    fun decrypt(value: String): String {
        if (value.isEmpty()) return ""
        if (!value.startsWith(PREFIX)) return value
        return try {
            val payload = String(
                Base64.decode(value.removePrefix(PREFIX), Base64.NO_WRAP),
                Charsets.UTF_8,
            )
            val (ivPart, dataPart) = payload.split(":", limit = 2)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(
                Cipher.DECRYPT_MODE,
                secretKey(),
                GCMParameterSpec(TAG_BITS, Base64.decode(ivPart, Base64.NO_WRAP)),
            )
            String(cipher.doFinal(Base64.decode(dataPart, Base64.NO_WRAP)), Charsets.UTF_8)
        } catch (error: Exception) {
            Log.w(TAG, "déchiffrement impossible", error)
            ""
        }
    }

    /** Vérifie que le Keystore répond (diagnostic affiché dans les réglages). */
    fun available(): Boolean = try {
        encrypt("test").isNotEmpty() && decrypt(encrypt("test")) == "test"
    } catch (_: Exception) {
        false
    }
}
