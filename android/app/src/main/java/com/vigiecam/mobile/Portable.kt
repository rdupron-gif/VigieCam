package com.vigiecam.mobile

import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.SecretKey
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec

/**
 * Export / import de la liste des caméras entre deux téléphones.
 *
 * Les mots de passe ne peuvent pas être recopiés tels quels : ils sont chiffrés
 * par le Keystore, lié à l'appareil. On les réchiffre donc avec une phrase
 * secrète choisie par l'utilisateur (PBKDF2 + AES-GCM), ou on les laisse vides
 * en demandant de les ressaisir à l'import.
 */
object Portable {

    const val APP = "VigieCam"
    const val FORMAT = 2
    const val EXTENSION = "vigiecam"
    private const val CIPHER = "AES-256-GCM+PBKDF2-SHA256"
    private const val ITERATIONS = 120_000
    private const val SALT_BYTES = 16
    private const val TAG_BITS = 128

    /** Erreur lisible, présentée telle quelle à l'utilisateur. */
    class ImportException(message: String) : Exception(message)

    /** Résultat d'un import : caméras trouvées et mots de passe à ressaisir. */
    data class Imported(val cameras: List<Camera>, val missingPasswords: Int)

    fun suggestedFileName(): String {
        val stamp = java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.FRANCE)
            .format(java.util.Date())
        return "vigiecam-$stamp.$EXTENSION"
    }

    /** Construit le fichier d'échange. Sans phrase secrète, les mots de passe ne sortent pas. */
    fun export(cameras: List<Camera>, passphrase: CharArray?): String {
        val root = JSONObject()
            .put("app", APP)
            .put("format", FORMAT)
            .put("exportedAt", System.currentTimeMillis())

        val array = JSONArray()
        if (passphrase != null && passphrase.isNotEmpty()) {
            val salt = ByteArray(SALT_BYTES).also { SecureRandom().nextBytes(it) }
            val key = deriveKey(passphrase, salt)
            root.put("cipher", CIPHER).put("salt", encode(salt))
            cameras.forEach { camera ->
                val json = camera.toJson(encrypt(camera.password, key))
                array.put(json)
            }
        } else {
            cameras.forEach { camera ->
                val json = camera.toJson("")
                json.put("passwordNeeded", camera.password.isNotEmpty())
                array.put(json)
            }
        }
        root.put("cameras", array)
        return root.toString(2)
    }

    /**
     * Relit un fichier d'échange.
     *
     * @param passphrase obligatoire si le fichier a été exporté avec protection.
     */
    fun import(text: String, passphrase: CharArray?): Imported {
        val root = try {
            JSONObject(text)
        } catch (_: Exception) {
            throw ImportException("Ce fichier n'est pas un export VigieCam.")
        }
        if (root.optString("app") != APP) {
            throw ImportException("Ce fichier n'est pas un export VigieCam.")
        }
        val format = root.optInt("format", 0)
        if (format > FORMAT) {
            throw ImportException("Ce fichier vient d'une version plus récente de VigieCam.")
        }
        val array = root.optJSONArray("cameras")
            ?: throw ImportException("Aucune caméra dans ce fichier.")

        val salt = root.optString("salt").takeIf { it.isNotEmpty() }
        val key: SecretKey? = if (salt != null) {
            val phrase = passphrase
                ?: throw ImportException("Ce fichier est protégé par une phrase secrète.")
            deriveKey(phrase, decode(salt))
        } else {
            null
        }

        val cameras = mutableListOf<Camera>()
        var missing = 0
        for (index in 0 until array.length()) {
            val json = array.optJSONObject(index) ?: continue
            val stored = json.optString("password")
            val password = if (key != null && stored.isNotEmpty()) {
                decrypt(stored, key)
            } else {
                if (key == null && json.optBoolean("passwordNeeded")) missing++
                ""
            }
            cameras.add(Camera.fromJson(json, password))
        }
        if (cameras.isEmpty()) throw ImportException("Aucune caméra lisible dans ce fichier.")
        return Imported(cameras, missing)
    }

    /** Vrai si le fichier exige une phrase secrète (utile pour l'écran d'import). */
    fun isProtected(text: String): Boolean = try {
        val root = JSONObject(text)
        root.optString("cipher").isNotEmpty()
    } catch (_: Exception) {
        false
    }

    /**
     * Fusionne un import avec la liste existante : les caméras déjà présentes
     * (même identifiant, sinon même nom + même URL) sont mises à jour au lieu
     * d'être dupliquées.
     */
    fun merge(existing: List<Camera>, incoming: List<Camera>): MutableList<Camera> {
        val result = existing.toMutableList()
        incoming.forEach { camera ->
            val position = result.indexOfFirst { it.id == camera.id }
                .takeIf { it >= 0 }
                ?: result.indexOfFirst { it.displayName == camera.displayName && it.url == camera.url }
            if (position >= 0) {
                val previous = result[position]
                val password = if (camera.password.isEmpty()) previous.password else camera.password
                result[position] = camera.copy(
                    id = previous.id,
                    password = password,
                    transport = camera.transport.ifEmpty { previous.transport },
                )
            } else {
                result.add(
                    camera.copy(
                        id = if (result.any { it.id == camera.id }) {
                            Camera().id
                        } else {
                            camera.id
                        },
                    ),
                )
            }
        }
        return result
    }

    // ----- cryptographie -----------------------------------------------------
    private fun deriveKey(passphrase: CharArray, salt: ByteArray): SecretKey {
        val spec = PBEKeySpec(passphrase, salt, ITERATIONS, 256)
        val factory = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
        return SecretKeySpec(factory.generateSecret(spec).encoded, "AES")
    }

    private fun encrypt(value: String, key: SecretKey): String {
        if (value.isEmpty()) return ""
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key)
        val encrypted = cipher.doFinal(value.toByteArray(Charsets.UTF_8))
        return encode(cipher.iv) + ":" + encode(encrypted)
    }

    private fun decrypt(value: String, key: SecretKey): String {
        return try {
            val parts = value.split(":", limit = 2)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(
                Cipher.DECRYPT_MODE,
                key,
                GCMParameterSpec(TAG_BITS, decode(parts[0])),
            )
            String(cipher.doFinal(decode(parts[1])), Charsets.UTF_8)
        } catch (_: Exception) {
            // Mauvais mot de passe ou fichier modifié : on préfère tout arrêter.
            throw ImportException("Phrase secrète incorrecte, ou fichier modifié.")
        }
    }

    private fun encode(bytes: ByteArray): String = Base64.encodeToString(bytes, Base64.NO_WRAP)

    private fun decode(text: String): ByteArray = Base64.decode(text, Base64.NO_WRAP)
}
