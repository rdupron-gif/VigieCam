package com.vigiecam.mobile

import android.content.Context
import android.graphics.Typeface
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat

/** Conteneur qui garde un rapport largeur/hauteur fixe (16:9 par défaut). */
class AspectFrameLayout(
    context: Context,
    private val ratio: Float = 16f / 9f,
) : FrameLayout(context) {
    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val width = MeasureSpec.getSize(widthMeasureSpec)
        val height = (width / ratio).toInt()
        super.onMeasure(
            MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY),
            MeasureSpec.makeMeasureSpec(height, MeasureSpec.EXACTLY),
        )
    }
}

/** Petits utilitaires d'interface partagés par les écrans. */
object Ui {

    /** Décale la vue sous la barre d'état et au-dessus de la barre de navigation. */
    fun applySystemBarsPadding(view: View) {
        ViewCompat.setOnApplyWindowInsetsListener(view) { target, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars())
            target.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }
    }

    fun dp(context: Context, value: Int): Int =
        (value * context.resources.displayMetrics.density).toInt()

    fun dp(context: Context, value: Float): Int =
        (value * context.resources.displayMetrics.density).toInt()

    fun text(
        context: Context,
        value: CharSequence,
        sizeSp: Float = 14f,
        colorRes: Int = R.color.vigie_text,
        bold: Boolean = false,
    ): TextView = TextView(context).apply {
        text = value
        textSize = sizeSp
        setTextColor(ContextCompat.getColor(context, colorRes))
        if (bold) typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
    }

    fun marginParams(
        width: Int,
        height: Int,
        left: Int = 0,
        top: Int = 0,
        right: Int = 0,
        bottom: Int = 0,
    ): ViewGroup.MarginLayoutParams =
        ViewGroup.MarginLayoutParams(width, height).apply {
            setMargins(left, top, right, bottom)
        }

    fun vertical(context: Context, spacingDp: Int = 0): LinearLayout = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        if (spacingDp > 0) {
            val space = dp(context, spacingDp)
            setPadding(space, space, space, space)
        }
    }

    /** Étiquette de section en majuscules discrètes. */
    fun sectionLabel(context: Context, label: String): TextView = text(
        context,
        label.uppercase(),
        sizeSp = 11.5f,
        colorRes = R.color.vigie_text_muted,
        bold = true,
    ).apply {
        letterSpacing = 0.08f
        setPadding(0, dp(context, 14), 0, dp(context, 4))
    }

    fun divider(context: Context): View = View(context).apply {
        setBackgroundColor(ContextCompat.getColor(context, R.color.vigie_border))
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(context, 1))
            .apply { topMargin = dp(context, 6); bottomMargin = dp(context, 6) }
    }
}
