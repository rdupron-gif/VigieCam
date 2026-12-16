package com.vigiecam.mobile

import android.content.Context
import android.view.GestureDetector
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View

/**
 * Couche tactile transparente au-dessus de l'image : pincer pour zoomer,
 * double-tap pour alterner 1× / 2,5×, simple tap pour les commandes.
 *
 * Le zoom est appliqué par libVLC (`MediaPlayer.setScale`) : l'image reste sur
 * le chemin matériel, sans copie d'image supplémentaire.
 */
class ZoomTouchLayer(
    context: Context,
    private val onSingleTap: () -> Unit,
    private val onZoomChanged: (Float) -> Unit,
) : View(context) {

    var scale: Float = MIN_SCALE
        private set

    private val scaleDetector = ScaleGestureDetector(
        context,
        object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
            override fun onScale(detector: ScaleGestureDetector): Boolean {
                setScale(scale * detector.scaleFactor)
                return true
            }
        },
    )

    private val gestureDetector = GestureDetector(
        context,
        object : GestureDetector.SimpleOnGestureListener() {
            override fun onDown(event: MotionEvent): Boolean = true

            override fun onSingleTapConfirmed(event: MotionEvent): Boolean {
                onSingleTap()
                return true
            }

            override fun onDoubleTap(event: MotionEvent): Boolean {
                if (scale > 1.05f) reset() else setScale(DOUBLE_TAP_SCALE)
                return true
            }
        },
    )

    init {
        isClickable = true
        setBackgroundColor(0x00000000)
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        scaleDetector.onTouchEvent(event)
        gestureDetector.onTouchEvent(event)
        return true
    }

    /** Fixe le facteur de zoom (borné) et prévient l'appelant. */
    fun setScale(value: Float) {
        val clamped = value.coerceIn(MIN_SCALE, MAX_SCALE)
        if (kotlin.math.abs(clamped - scale) < 0.01f) return
        scale = clamped
        onZoomChanged(scale)
    }

    fun reset() {
        if (scale == MIN_SCALE) {
            onZoomChanged(scale)
            return
        }
        scale = MIN_SCALE
        onZoomChanged(scale)
    }

    /** Libellé affiché dans la barre du haut (« 2,5× »). */
    fun label(): String = String.format("%.1f", scale).replace('.', ',') + "×"

    companion object {
        const val MIN_SCALE = 1f
        const val MAX_SCALE = 6f
        private const val DOUBLE_TAP_SCALE = 2.5f
    }
}
