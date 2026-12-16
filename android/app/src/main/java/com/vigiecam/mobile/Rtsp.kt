package com.vigiecam.mobile

import java.net.URLDecoder

/** Assemblage et validation des URL RTSP (même logique que `src/vigiecam/rtsp.py`). */
object Rtsp {

    // Seuls ces caractères cassent réellement la structure d'une URL.
    private val RESERVED = mapOf(
        '@' to "%40",
        ':' to "%3A",
        '/' to "%2F",
        '?' to "%3F",
        '#' to "%23",
        '%' to "%25",
        ' ' to "%20",
        '\\' to "%5C",
    )

    fun encodeUserInfo(value: String): String =
        value.map { char -> RESERVED[char] ?: char.toString() }.joinToString("")

    /** Remplace le mot de passe par « •••• » pour l'affichage. */
    fun maskCredentials(url: String): String {
        val marker = "://"
        val index = url.indexOf(marker)
        if (index < 0) return url
        val scheme = url.substring(0, index)
        val rest = url.substring(index + marker.length)
        val at = rest.lastIndexOf('@')
        if (at < 0) return url
        val userInfo = rest.substring(0, at)
        val hostPart = rest.substring(at + 1)
        val colon = userInfo.indexOf(':')
        val masked = if (colon >= 0) userInfo.substring(0, colon) + ":••••" else userInfo
        return "$scheme$marker$masked@$hostPart"
    }

    data class HostPort(val host: String, val port: Int)

    fun splitHostPort(camera: Camera): HostPort {
        var host = camera.host.trim()
        if (host.contains("://")) host = host.substringAfter("://")
        host = host.substringBefore("/")
        var port = if (camera.port > 0) camera.port else Brands.get(camera.brand).defaultPort
        if (host.contains(":") && !host.startsWith("[")) {
            val candidatePort = host.substringAfterLast(':')
            if (candidatePort.isNotEmpty() && candidatePort.all { it.isDigit() }) {
                host = host.substringBeforeLast(':')
                port = candidatePort.toIntOrNull() ?: port
            }
        }
        return HostPort(host.trim('[', ']'), if (port <= 0) 554 else port)
    }

    fun buildUrl(camera: Camera): String {
        val brand = Brands.get(camera.brand)
        val (host, port) = splitHostPort(camera)
        if (brand.isCustom) return expandCustom(camera, host, port)

        var path = Brands.pathFor(brand, camera.stream, camera.channel)
        if (path.isEmpty()) return ""
        if (!path.startsWith("/")) path = "/$path"

        val credentials = buildString {
            if (camera.username.isNotEmpty()) {
                append(encodeUserInfo(camera.username))
                if (camera.password.isNotEmpty()) append(':').append(encodeUserInfo(camera.password))
                append('@')
            }
        }
        val target = host.ifEmpty { "192.168.1.10" }
        return "rtsp://$credentials$target:$port$path"
    }

    private fun expandCustom(camera: Camera, host: String, port: Int): String {
        val template = camera.customUrl.trim()
        if (template.isEmpty()) return ""
        var url = template
            .replace("{user}", encodeUserInfo(camera.username))
            .replace("{username}", encodeUserInfo(camera.username))
            .replace("{password}", encodeUserInfo(camera.password))
            .replace("{host}", host)
            .replace("{port}", port.toString())
            .replace("{channel}", (if (camera.channel <= 0) 1 else camera.channel).toString())
        if (url.contains("{") && url.contains("}")) {
            // Variables inconnues : on retente sans encodage, comme la version PC.
            url = template
                .replace("{user}", camera.username)
                .replace("{username}", camera.username)
                .replace("{password}", camera.password)
                .replace("{host}", host)
                .replace("{port}", port.toString())
                .replace("{channel}", (if (camera.channel <= 0) 1 else camera.channel).toString())
        }
        return url
    }

    /** Problèmes empêchant la lecture du flux (liste vide si tout va bien). */
    fun validate(camera: Camera): List<String> {
        val problems = mutableListOf<String>()
        if (camera.name.isBlank()) problems += "Donne un nom à la caméra."

        val url = buildUrl(camera)
        if (url.isEmpty()) {
            problems += "Renseigne l'URL du flux RTSP."
            return problems
        }

        val lower = url.lowercase()
        if (!lower.startsWith("rtsp://") && !lower.startsWith("rtsps://") &&
            !lower.startsWith("http://") && !lower.startsWith("https://")
        ) {
            problems += "L'URL doit commencer par rtsp:// (ou rtsps://)."
        }

        val parsed = try {
            java.net.URI(url)
        } catch (_: Exception) {
            null
        }
        if (parsed == null || parsed.host.isNullOrBlank()) {
            problems += "L'adresse IP ou le nom d'hôte est invalide."
        }
        if (parsed != null && parsed.path.isNullOrBlank()) {
            problems += "Le chemin du flux est vide."
        }
        if (!Brands.get(camera.brand).isCustom && (camera.port < 1 || camera.port > 65535)) {
            problems += "Le port doit être entre 1 et 65535."
        }
        return problems
    }

    /** Décode « %40 » et compagnie (retour arrière de l'encodage pour l'édition). */
    fun decodeSafely(value: String): String = try {
        URLDecoder.decode(value, "UTF-8")
    } catch (_: Exception) {
        value
    }
}
