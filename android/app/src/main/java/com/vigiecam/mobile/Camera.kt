package com.vigiecam.mobile

import org.json.JSONObject
import java.util.UUID

const val STREAM_MAIN = "main"
const val STREAM_SUB = "sub"

/** Une caméra telle que saisie par l'utilisateur (mot de passe en clair en mémoire). */
data class Camera(
    val id: String = UUID.randomUUID().toString().replace("-", "").take(12),
    val name: String = "",
    val brand: String = "hikvision",
    val host: String = "",
    val port: Int = 554,
    val username: String = "",
    val password: String = "",
    val channel: Int = 1,
    val stream: String = STREAM_MAIN,
    val transport: String = "tcp",
    val customUrl: String = "",
    val enabled: Boolean = true,
) {
    val url: String get() = Rtsp.buildUrl(this)
    val displayName: String get() = name.ifBlank { host.ifBlank { "Caméra" } }
    val brandLabel: String get() = Brands.get(brand).label

    fun toJson(passwordCipher: String): JSONObject = JSONObject().apply {
        put("id", id)
        put("name", name)
        put("brand", brand)
        put("host", host)
        put("port", port)
        put("username", username)
        put("password", passwordCipher)
        put("channel", channel)
        put("stream", stream)
        put("transport", transport)
        put("customUrl", customUrl)
        put("enabled", enabled)
    }

    companion object {
        fun fromJson(json: JSONObject, password: String): Camera = Camera(
            id = json.optString("id").ifBlank {
                UUID.randomUUID().toString().replace("-", "").take(12)
            },
            name = json.optString("name"),
            brand = json.optString("brand", "hikvision"),
            host = json.optString("host"),
            port = json.optInt("port", 554),
            username = json.optString("username"),
            password = password,
            channel = json.optInt("channel", 1),
            stream = json.optString("stream", STREAM_MAIN),
            transport = json.optString("transport", "tcp"),
            customUrl = json.optString("customUrl"),
            enabled = json.optBoolean("enabled", true),
        )
    }
}
