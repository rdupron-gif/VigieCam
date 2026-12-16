package com.vigiecam.mobile

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.util.AttributeSet
import android.util.Log
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.content.ContextCompat
import org.videolan.libvlc.MediaPlayer
import org.videolan.libvlc.util.VLCVideoLayout

/**
 * Vignette d'une caméra : surface de rendu libVLC, titre, état et reconnexion
 * automatique (même comportement que la version PC).
 */
class CameraTile @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
) : FrameLayout(context, attrs) {

    private val videoLayout = VLCVideoLayout(context)
    private val titleView = TextView(context)
    private val statusView = TextView(context)
    private val menuButton = ImageButton(context)
    private val handler = Handler(Looper.getMainLooper())

    private var player: MediaPlayer? = null
    private var camera: Camera? = null
    private var prefs: Prefs? = null
    private var wanted = false
    private var retryRunnable: Runnable? = null
    private var started = false

    var onOpen: ((Camera) -> Unit)? = null
    var onMenu: ((Camera, View) -> Unit)? = null

    init {
        background = roundedBackground()
        clipToOutline = true
        outlineProvider = object : android.view.ViewOutlineProvider() {
            override fun getOutline(view: View, outline: android.graphics.Outline) {
                val radius = 14f * resources.displayMetrics.density
                outline.setRoundRect(0, 0, view.width, view.height, radius)
            }
        }

        addView(videoLayout, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT))

        titleView.apply {
            setTextColor(Color.WHITE)
            textSize = 12.5f
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            maxLines = 1
            ellipsize = android.text.TextUtils.TruncateAt.END
            setShadowLayer(6f, 0f, 1f, Color.BLACK)
        }

        menuButton.apply {
            setImageDrawable(ContextCompat.getDrawable(context, R.drawable.ic_more))
            setColorFilter(Color.WHITE)
            background = null
            contentDescription = "Options de la caméra"
            setOnClickListener { camera?.let { item -> onMenu?.invoke(item, menuButton) } }
        }

        val titleRow = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(10), dp(4), dp(4), dp(4))
            background = android.graphics.drawable.GradientDrawable(
                android.graphics.drawable.GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(0xB3000000.toInt(), 0x00000000),
            )
            addView(titleView, LinearLayout.LayoutParams(0, LayoutParams.WRAP_CONTENT, 1f))
            addView(menuButton, LinearLayout.LayoutParams(dp(32), dp(32)))
        }
        addView(titleRow, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT, Gravity.TOP))

        statusView.apply {
            setTextColor(ContextCompat.getColor(context, R.color.vigie_text_muted))
            textSize = 12f
            gravity = Gravity.CENTER
            setPadding(dp(16), dp(8), dp(16), dp(8))
            setBackgroundColor(0xCC0A0D13.toInt())
        }
        addView(
            statusView,
            LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.CENTER),
        )

        setOnClickListener { camera?.let { item -> onOpen?.invoke(item) } }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun roundedBackground() = android.graphics.drawable.GradientDrawable().apply {
        cornerRadius = 14f * resources.displayMetrics.density
        setColor(ContextCompat.getColor(context, R.color.vigie_surface))
        setStroke(
            (1.2f * resources.displayMetrics.density).toInt(),
            ContextCompat.getColor(context, R.color.vigie_border),
        )
    }

    /** Démarre (ou redémarre) la lecture du flux. */
    @SuppressLint("SetTextI18n")
    fun start(target: Camera, currentPrefs: Prefs) {
        stop()
        camera = target
        prefs = currentPrefs
        wanted = true
        started = false
        titleView.text = target.displayName
        videoLayout.visibility = View.VISIBLE
        play()
    }

    /** Affiche la vignette sans lancer le flux (au-delà de la limite de lecteurs). */
    fun showPlaceholder(target: Camera, hint: String) {
        stop()
        camera = target
        titleView.text = target.displayName
        showStatus(hint, muted = true)
    }

    private fun play() {
        val target = camera ?: return
        val currentPrefs = prefs ?: return
        if (!wanted) return

        showStatus("Connexion…", muted = true)
        val media = try {
            Vlc.media(context, target, currentPrefs.cachingMillis, currentPrefs.hardwareDecoding)
        } catch (error: Exception) {
            Log.w(TAG, "média impossible", error)
            null
        }
        if (media == null) {
            showStatus("URL du flux invalide", muted = false)
            return
        }

        val created = MediaPlayer(Vlc.engine(context, currentPrefs.hardwareDecoding))
        created.setEventListener(object : MediaPlayer.EventListener {
            override fun onEvent(event: MediaPlayer.Event) = onPlayerEvent(event)
        })
        created.attachViews(videoLayout, null, false, false)
        created.media = media
        media.release()
        created.play()
        player = created
    }

    private fun onPlayerEvent(event: MediaPlayer.Event) {
        when (event.type) {
            MediaPlayer.Event.Playing, MediaPlayer.Event.Vout -> handler.post {
                started = true
                showStatus(null, muted = true)
            }
            MediaPlayer.Event.Buffering -> {
                val percent = event.buffering.toInt()
                if (!started && percent in 1..99) {
                    handler.post { showStatus("Mise en mémoire $percent %", muted = true) }
                }
            }

            MediaPlayer.Event.EncounteredError, MediaPlayer.Event.EndReached -> handler.post {
                showStatus("Flux indisponible — nouvelle tentative…", muted = false)
                scheduleRetry()
            }

            else -> Unit
        }
    }

    private fun scheduleRetry() {
        retryRunnable?.let { handler.removeCallbacks(it) }
        val runnable = Runnable {
            if (wanted) {
                started = false
                releasePlayer()
                play()
            }
        }
        retryRunnable = runnable
        handler.postDelayed(runnable, RETRY_DELAY_MS)
    }

    private fun showStatus(message: String?, muted: Boolean) {
        if (message == null) {
            statusView.visibility = View.GONE
            return
        }
        statusView.visibility = View.VISIBLE
        statusView.text = message
        statusView.setTextColor(
            ContextCompat.getColor(
                context,
                if (muted) R.color.vigie_text_muted else R.color.vigie_text,
            )
        )
    }

    private fun releasePlayer() {
        val current = player ?: return
        player = null
        try {
            current.stop()
            current.detachViews()
        } catch (error: Exception) {
            Log.w(TAG, "arrêt du lecteur", error)
        }
        current.release()
    }

    /** Arrête la lecture et libère le décodeur (mise en pause de l'écran). */
    fun stop() {
        wanted = false
        retryRunnable?.let { handler.removeCallbacks(it) }
        retryRunnable = null
        releasePlayer()
        showStatus("En pause", muted = true)
    }

    fun release() {
        stop()
        camera = null
        prefs = null
    }

    override fun onDetachedFromWindow() {
        release()
        super.onDetachedFromWindow()
    }

    companion object {
        private const val TAG = "VigieCam.Tile"
        private const val RETRY_DELAY_MS = 6_000L
    }
}
