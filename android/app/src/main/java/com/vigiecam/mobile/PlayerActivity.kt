package com.vigiecam.mobile

import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import org.videolan.libvlc.MediaPlayer
import org.videolan.libvlc.util.VLCVideoLayout

/** Plein écran sur une caméra, avec commandes discrètes. */
class PlayerActivity : AppCompatActivity() {

    private lateinit var video: VLCVideoLayout
    private lateinit var status: TextView
    private lateinit var overlay: FrameLayout
    private lateinit var zoomFrame: AspectFrameLayout
    private lateinit var zoomLayer: ZoomTouchLayer
    private var zoomLabel: TextView? = null
    private lateinit var playButton: ImageButton
    private lateinit var muteButton: ImageButton

    private var player: MediaPlayer? = null
    private var camera: Camera? = null
    private var prefs: Prefs? = null
    private var muted = false
    private var retry: Runnable? = null
    private var started = false
    private val handler = Handler(Looper.getMainLooper())

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)

        val id = intent.getStringExtra(EXTRA_CAMERA_ID)
        camera = CameraStore(this).load().firstOrNull { it.id == id }
        if (camera == null) {
            finish()
            return
        }

        if (prefs?.keepScreenOn == true) {
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }
        WindowCompat.setDecorFitsSystemWindows(window, false)
        window.statusBarColor = Color.BLACK
        window.navigationBarColor = Color.BLACK

        val root = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        setContentView(root)

        // Cadre 16:9 centré : l'image reste au milieu de l'écran, pas collée en haut.
        zoomFrame = AspectFrameLayout(this)
        root.addView(
            zoomFrame,
            FrameLayout.LayoutParams(-1, -2, Gravity.CENTER),
        )
        video = VLCVideoLayout(this)
        zoomFrame.addView(video, FrameLayout.LayoutParams(-1, -1))

        status = TextView(this).apply {
            text = "Connexion…"
            setTextColor(Color.WHITE)
            textSize = 13.5f
            gravity = Gravity.CENTER
            setPadding(32, 16, 32, 16)
            setBackgroundColor(0x66000000)
        }
        root.addView(status, FrameLayout.LayoutParams(-2, -2, Gravity.CENTER))

        // Couche tactile : pincer pour zoomer, glisser pour se déplacer,
        // double-tap pour 1× / 2,5×, simple tap pour les commandes.
        zoomLayer = ZoomTouchLayer(
            this,
            onSingleTap = { toggleOverlay() },
            onZoomChanged = { scale -> applyZoom(scale) },
        )
        root.addView(zoomLayer, FrameLayout.LayoutParams(-1, -1))

        overlay = FrameLayout(this)
        val topBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), dp(10), dp(8), dp(8))
            setBackgroundColor(0xCC000000.toInt())
            addView(
                TextView(this@PlayerActivity).apply {
                    text = camera?.displayName ?: ""
                    setTextColor(Color.WHITE)
                    textSize = 15f
                    typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
                    maxLines = 1
                    ellipsize = android.text.TextUtils.TruncateAt.END
                },
                LinearLayout.LayoutParams(0, -2, 1f),
            )
            val label = TextView(this@PlayerActivity).apply {
                setTextColor(Color.WHITE)
                textSize = 13f
                typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
                setPadding(dp(10), 0, dp(10), 0)
                visibility = View.GONE
                contentDescription = "Réinitialiser le zoom"
                setOnClickListener { zoomLayer.reset() }
            }
            zoomLabel = label
            addView(label, LinearLayout.LayoutParams(-2, -2))
            addView(muteButton(), LinearLayout.LayoutParams(dp(44), dp(44)))
            addView(closeButton(), LinearLayout.LayoutParams(dp(44), dp(44)))
        }
        overlay.addView(topBar, FrameLayout.LayoutParams(-1, -2, Gravity.TOP))

        val bottomBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(0, dp(6), 0, dp(20))
            setBackgroundColor(0x99000000.toInt())
            addView(playButton(), LinearLayout.LayoutParams(dp(52), dp(52)))
        }
        overlay.addView(bottomBar, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM))

        root.addView(overlay, FrameLayout.LayoutParams(-1, -1))
        hideSystemBars()
    }

    private fun dp(value: Int): Int = Ui.dp(this, value)

    private fun icon(res: Int, description: String, onClick: () -> Unit): ImageButton =
        ImageButton(this).apply {
            setImageDrawable(ContextCompat.getDrawable(this@PlayerActivity, res))
            setColorFilter(Color.WHITE)
            background = null
            contentDescription = description
            setOnClickListener { onClick() }
        }

    private fun muteButton(): ImageButton = icon(R.drawable.ic_volume, "Son") { toggleMute() }
        .also { muteButton = it }

    private fun closeButton(): ImageButton = icon(R.drawable.ic_close, "Fermer") { finish() }

    private fun playButton(): ImageButton = icon(R.drawable.ic_pause, "Lecture / pause") {
        togglePlayback()
    }.also { playButton = it }

    private fun hideSystemBars() {
        WindowInsetsControllerCompat(window, window.decorView).apply {
            hide(WindowInsetsCompat.Type.systemBars())
            systemBarsBehavior =
                WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        }
    }

    private fun toggleOverlay() {
        overlay.visibility = if (overlay.visibility == View.VISIBLE) View.GONE else View.VISIBLE
        if (overlay.visibility == View.VISIBLE) hideSystemBars()
    }

    override fun onStart() {
        super.onStart()
        play()
    }

    private fun play() {
        val target = camera ?: return
        val currentPrefs = prefs ?: return
        releasePlayer()
        started = false

        val media = Vlc.media(this, target, currentPrefs.cachingMillis, currentPrefs.hardwareDecoding)
        if (media == null) {
            status.text = "URL du flux invalide"
            return
        }
        val created = MediaPlayer(Vlc.engine(this, currentPrefs.hardwareDecoding))
        created.setEventListener(object : MediaPlayer.EventListener {
            override fun onEvent(event: MediaPlayer.Event) {
                when (event.type) {
                    MediaPlayer.Event.Playing, MediaPlayer.Event.Vout -> handler.post {
                        started = true
                        status.visibility = View.GONE
                        playButton.setImageDrawable(
                            ContextCompat.getDrawable(this@PlayerActivity, R.drawable.ic_pause),
                        )
                    }

                    MediaPlayer.Event.Buffering -> {
                        val percent = event.buffering.toInt()
                        if (!started && percent in 1..99) handler.post {
                            status.visibility = View.VISIBLE
                            status.text = "Mise en mémoire $percent %"
                        }
                    }

                    MediaPlayer.Event.EncounteredError, MediaPlayer.Event.EndReached -> handler.post {
                        status.visibility = View.VISIBLE
                        status.text = "Flux indisponible — nouvelle tentative…"
                        scheduleRetry()
                    }

                    else -> Unit
                }
            }
        })
        created.attachViews(video, null, false, false)
        created.media = media
        media.release()
        created.setVolume(if (muted) 0 else 100)
        created.play()
        player = created
        created.scale = zoomLayer.scale
    }

    private fun scheduleRetry() {
        retry?.let { handler.removeCallbacks(it) }
        val runnable = Runnable { play() }
        retry = runnable
        handler.postDelayed(runnable, RETRY_DELAY_MS)
    }

    /** Applique le zoom demandé par les gestes et met à jour le libellé. */
    private fun applyZoom(scale: Float) {
        player?.scale = scale
        zoomLabel?.apply {
            visibility = if (scale > 1.05f) View.VISIBLE else View.GONE
            text = zoomLayer.label()
        }
    }

    private fun togglePlayback() {
        val current = player ?: return
        if (current.isPlaying) {
            current.pause()
            playButton.setImageDrawable(ContextCompat.getDrawable(this, R.drawable.ic_play))
        } else {
            current.play()
            playButton.setImageDrawable(ContextCompat.getDrawable(this, R.drawable.ic_pause))
        }
    }

    private fun toggleMute() {
        muted = !muted
        player?.setVolume(if (muted) 0 else 100)
        muteButton.setImageDrawable(
            ContextCompat.getDrawable(this, if (muted) R.drawable.ic_mute else R.drawable.ic_volume),
        )
    }

    private fun releasePlayer() {
        retry?.let { handler.removeCallbacks(it) }
        retry = null
        val current = player ?: return
        player = null
        try {
            current.stop()
            current.detachViews()
        } catch (_: Exception) {
            // lecteur déjà arrêté
        }
        current.release()
    }

    override fun onStop() {
        releasePlayer()
        zoomLayer.reset()
        super.onStop()
    }

    override fun onDestroy() {
        releasePlayer()
        super.onDestroy()
    }

    companion object {
        const val EXTRA_CAMERA_ID = "camera_id"
        private const val RETRY_DELAY_MS = 6_000L
    }
}
