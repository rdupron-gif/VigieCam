package com.vigiecam.mobile

import android.content.Context
import android.net.Uri
import android.util.Log
import org.videolan.libvlc.LibVLC
import org.videolan.libvlc.Media
import org.videolan.libvlc.MediaPlayer

/**
 * Instance partagée de libVLC (moteur identique à la version PC) et fabrique de
 * lecteurs. Une seule instance suffit : chaque vignette crée son MediaPlayer.
 */
object Vlc {

    private const val TAG = "VigieCam.Vlc"
    private var instance: LibVLC? = null
    private var instanceHwDec: Boolean? = null

    fun engine(context: Context, hardwareDecoding: Boolean): LibVLC {
        val existing = instance
        if (existing != null && instanceHwDec == hardwareDecoding) return existing
        existing?.release()

        val options = mutableListOf(
            "--no-video-title-show",
            "--no-spu",
            "--no-sub-autodetect-file",
            "--no-drop-late-frames",
            "--no-skip-frames",
            "--no-audio-time-stretch",
            "--avcodec-hw=" + if (hardwareDecoding) "mediacodec" else "none",
        )
        val created = LibVLC(context.applicationContext, options)
        instance = created
        instanceHwDec = hardwareDecoding
        Log.i(TAG, "libVLC ${LibVLC.version()} — décodage ${if (hardwareDecoding) "matériel" else "logiciel"}")
        return created
    }

    /** Prépare une Media RTSP avec les options de latence et de transport. */
    fun media(
        context: Context,
        camera: Camera,
        cachingMillis: Int,
        hardwareDecoding: Boolean,
    ): Media? {
        val url = camera.url
        if (url.isEmpty()) return null
        val media = Media(engine(context, hardwareDecoding), Uri.parse(url))
        media.setHWDecoderEnabled(hardwareDecoding, false)
        media.addOption(":network-caching=$cachingMillis")
        media.addOption(":live-caching=$cachingMillis")
        media.addOption(":clock-jitter=0")
        media.addOption(":clock-synchro=0")
        if (camera.transport == "tcp") {
            media.addOption(":rtsp-tcp")
        } else {
            media.addOption(":rtsp-udp")
        }
        return media
    }
}
