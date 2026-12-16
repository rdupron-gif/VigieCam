package com.vigiecam.mobile

import android.app.Dialog
import android.content.Context
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.view.Window
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.core.content.ContextCompat
import org.videolan.libvlc.MediaPlayer
import org.videolan.libvlc.util.VLCVideoLayout

/** Fenêtre « Tester le flux » : lecture réelle dans une boîte de dialogue. */
class PlayerDialog(
    context: Context,
    private val camera: Camera,
    private val prefs: Prefs,
    private val onClose: (() -> Unit)? = null,
) : Dialog(context, R.style.Theme_VigieCam_Black) {

    private var player: MediaPlayer? = null
    private lateinit var status: TextView
    private var started = false
    private var playing = true

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        requestWindowFeature(Window.FEATURE_NO_TITLE)

        val root = FrameLayout(context)
        val video = VLCVideoLayout(context)
        root.addView(video, FrameLayout.LayoutParams(-1, -1))

        status = TextView(context).apply {
            text = "Connexion…"
            setTextColor(Color.WHITE)
            textSize = 13f
            gravity = Gravity.CENTER
            setPadding(24, 12, 24, 12)
            setBackgroundColor(0xAA000000.toInt())
        }
        root.addView(
            status,
            FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.CENTER_HORIZONTAL).apply {
                topMargin = Ui.dp(context, 48)
            },
        )

        val bottom = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(16, 16, 16, 16)
            setBackgroundColor(0x66000000)
        }
        val toggle = com.google.android.material.button.MaterialButton(context).apply {
            text = "Pause"
            setOnClickListener {
                val current = player ?: return@setOnClickListener
                if (current.isPlaying) {
                    current.pause()
                    text = "Lecture"
                    playing = false
                } else {
                    current.play()
                    text = "Pause"
                    playing = true
                }
            }
        }
        val close = com.google.android.material.button.MaterialButton(context).apply {
            text = "Fermer"
            setOnClickListener { dismiss() }
        }
        bottom.addView(toggle)
        bottom.addView(
            close,
            LinearLayout.LayoutParams(-2, -1).apply { marginStart = Ui.dp(context, 12) },
        )
        root.addView(bottom, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM))

        setContentView(
            root,
            ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT,
            ),
        )
        window?.setLayout(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT,
        )
        Ui.applySystemBarsPadding(root)

        val media = Vlc.media(context, camera, prefs.cachingMillis, prefs.hardwareDecoding)
        if (media == null) {
            status.text = "URL du flux invalide"
            return
        }
        val created = MediaPlayer(Vlc.engine(context, prefs.hardwareDecoding))
        created.setEventListener(object : MediaPlayer.EventListener {
            override fun onEvent(event: MediaPlayer.Event) {
                when (event.type) {
                    MediaPlayer.Event.Playing, MediaPlayer.Event.Vout -> status.post {
                        started = true
                        status.visibility = android.view.View.GONE
                    }

                    MediaPlayer.Event.EncounteredError -> status.post {
                        status.visibility = android.view.View.VISIBLE
                        status.text = "Flux illisible — vérifie l'URL et les identifiants"
                        status.setTextColor(ContextCompat.getColor(context, R.color.vigie_error))
                    }

                    MediaPlayer.Event.Buffering -> {
                        val percent = event.buffering.toInt()
                        if (!started && percent in 1..99) status.post {
                            status.visibility = android.view.View.VISIBLE
                            status.text = "Mise en mémoire $percent %"
                        }
                    }

                    else -> Unit
                }
            }
        })
        created.attachViews(video, null, false, false)
        created.media = media
        media.release()
        created.play()
        player = created
    }

    override fun dismiss() {
        player?.let {
            try {
                it.stop()
                it.detachViews()
            } catch (_: Exception) {
                // rien à faire : la fenêtre se ferme
            }
            it.release()
        }
        player = null
        super.dismiss()
        onClose?.invoke()
    }
}

/** Indicateur de chargement utilisé dans l'écran de test. */
fun progressBar(context: Context): ProgressBar = ProgressBar(context).apply {
    indeterminateTintList = ContextCompat.getColorStateList(context, R.color.vigie_accent)
}
