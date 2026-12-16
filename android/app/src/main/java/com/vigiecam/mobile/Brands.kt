package com.vigiecam.mobile

/**
 * Catalogue des marques et de leurs gabarits d'URL RTSP.
 *
 * Même liste que la version PC (`src/vigiecam/brands.py`) : les gabarits ne
 * contiennent que la partie chemin, l'hôte et les identifiants sont assemblés
 * par [Rtsp].
 */
data class BrandPreset(
    val key: String,
    val label: String,
    val mainPath: String,
    val subPath: String? = null,
    val defaultPort: Int = 554,
    val supportsChannel: Boolean = false,
    val note: String = "",
) {
    val isCustom: Boolean get() = key == CUSTOM_KEY
}

const val CUSTOM_KEY = "custom"

object Brands {

    val ALL: List<BrandPreset> = listOf(
        BrandPreset(
            key = "hikvision",
            label = "Hikvision (IP, NVR, DVR)",
            mainPath = "/Streaming/Channels/{channel}01",
            subPath = "/Streaming/Channels/{channel}02",
            supportsChannel = true,
            note = "Canal 1 = caméra 1 sur un NVR. Le sous-flux (02) est plus léger.",
        ),
        BrandPreset(
            key = "dahua",
            label = "Dahua (IP, NVR, XVR)",
            mainPath = "/cam/realmonitor?channel={channel}&subtype=0",
            subPath = "/cam/realmonitor?channel={channel}&subtype=1",
            supportsChannel = true,
            note = "Sur un NVR, « canal » correspond au numéro de la caméra.",
        ),
        BrandPreset(
            key = "amcrest",
            label = "Amcrest (OEM Dahua)",
            mainPath = "/cam/realmonitor?channel={channel}&subtype=0",
            subPath = "/cam/realmonitor?channel={channel}&subtype=1",
            supportsChannel = true,
        ),
        BrandPreset(
            key = "lorex",
            label = "Lorex (OEM Dahua)",
            mainPath = "/cam/realmonitor?channel={channel}&subtype=0",
            subPath = "/cam/realmonitor?channel={channel}&subtype=1",
            supportsChannel = true,
        ),
        BrandPreset(
            key = "imou",
            label = "Imou (OEM Dahua)",
            mainPath = "/cam/realmonitor?channel={channel}&subtype=0",
            subPath = "/cam/realmonitor?channel={channel}&subtype=1",
            supportsChannel = true,
            note = "Les modèles récents exigent le mot de passe défini dans l'app Imou.",
        ),
        BrandPreset(
            key = "annke",
            label = "Annke (OEM Hikvision)",
            mainPath = "/Streaming/Channels/{channel}01",
            subPath = "/Streaming/Channels/{channel}02",
            supportsChannel = true,
        ),
        BrandPreset(
            key = "swann",
            label = "Swann (OEM Hikvision)",
            mainPath = "/Streaming/Channels/{channel}01",
            subPath = "/Streaming/Channels/{channel}02",
            supportsChannel = true,
            note = "Anciens modèles : /ch01/0 (utilise « URL personnalisée »).",
        ),
        BrandPreset(
            key = "tapo",
            label = "TP-Link Tapo",
            mainPath = "/stream1",
            subPath = "/stream2",
            note = "Active le RTSP dans l'app Tapo, puis crée un compte « caméra ».",
        ),
        BrandPreset(
            key = "vigi",
            label = "TP-Link VIGI",
            mainPath = "/stream1",
            subPath = "/stream2",
        ),
        BrandPreset(
            key = "reolink",
            label = "Reolink",
            mainPath = "/h264Preview_{channel:02d}_main",
            subPath = "/h264Preview_{channel:02d}_sub",
            supportsChannel = true,
            note = "Anciens firmwares : /Preview_XX_main. En HTTPS, choisir le port 443.",
        ),
        BrandPreset(
            key = "uniview",
            label = "Uniview / UNV",
            mainPath = "/media/video1",
            subPath = "/media/video2",
        ),
        BrandPreset(
            key = "axis",
            label = "Axis",
            mainPath = "/axis-media/media.amp",
            subPath = "/axis-media/media.amp?videocodec=h264&resolution=640x480",
        ),
        BrandPreset(
            key = "hanwha",
            label = "Hanwha / Wisenet / Samsung",
            mainPath = "/profile2/media.smp",
            subPath = "/profile3/media.smp",
        ),
        BrandPreset(
            key = "vivotek",
            label = "Vivotek",
            mainPath = "/live.sdp",
            subPath = "/live2.sdp",
        ),
        BrandPreset(
            key = "foscam",
            label = "Foscam",
            mainPath = "/videoMain",
            subPath = "/videoSub",
        ),
        BrandPreset(
            key = "instar",
            label = "INSTAR",
            mainPath = "/12",
            subPath = "/11",
        ),
        BrandPreset(
            key = "panasonic",
            label = "Panasonic",
            mainPath = "/MediaInput/h264/stream_1",
            subPath = "/MediaInput/h264/stream_2",
        ),
        BrandPreset(
            key = "bosch",
            label = "Bosch",
            mainPath = "/rtsp_tunnel?h26x=4&line=1&inst=1",
        ),
        BrandPreset(
            key = "geovision",
            label = "GeoVision",
            mainPath = "/CH{channel:03d}.sdp",
            defaultPort = 8554,
            supportsChannel = true,
        ),
        BrandPreset(
            key = "ezviz",
            label = "EZVIZ (code de vérification)",
            mainPath = "/Streaming/Channels/{channel}01",
            subPath = "/Streaming/Channels/{channel}02",
            supportsChannel = true,
            note = "Mot de passe = code de vérification à 6 lettres (app EZVIZ → RTSP).",
        ),
        BrandPreset(
            key = CUSTOM_KEY,
            label = "Autre / URL personnalisée",
            mainPath = "",
            note = "Colle l'URL complète ({user} {password} {host} {port} {channel}).",
        ),
    )

    private val byKey: Map<String, BrandPreset> = ALL.associateBy { it.key }

    fun get(key: String?): BrandPreset = byKey[key] ?: byKey.getValue(CUSTOM_KEY)

    /** Chemins du flux demandé (« main » ou « sub »), canal appliqué. */
    fun pathFor(brand: BrandPreset, stream: String, channel: Int): String {
        val template = if (stream == "sub" && brand.subPath != null) brand.subPath else brand.mainPath
        if (template.isEmpty()) return ""
        return formatChannel(template, channel)
    }

    fun formatChannel(template: String, channel: Int): String {
        val value = if (channel <= 0) 1 else channel
        var result = template.replace("{channel:02d}", "%02d".format(value))
        result = result.replace("{channel:03d}", "%03d".format(value))
        return result.replace("{channel}", value.toString())
    }
}
