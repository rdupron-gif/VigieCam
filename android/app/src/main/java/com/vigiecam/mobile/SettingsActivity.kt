package com.vigiecam.mobile

import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.material.appbar.MaterialToolbar
import com.google.android.material.materialswitch.MaterialSwitch
import org.videolan.libvlc.LibVLC

/** Réglages de lecture et informations sur l'application. */
class SettingsActivity : AppCompatActivity() {

    private lateinit var prefs: Prefs

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(ContextCompat.getColor(this@SettingsActivity, R.color.vigie_bg))
        }
        setContentView(root)
        Ui.applySystemBarsPadding(root)

        val toolbar = MaterialToolbar(this).apply {
            title = "Réglages"
            setTitleTextColor(ContextCompat.getColor(this@SettingsActivity, R.color.vigie_text))
            setBackgroundColor(ContextCompat.getColor(this@SettingsActivity, R.color.vigie_bg))
            setNavigationIcon(R.drawable.ic_close)
            setNavigationIconTint(ContextCompat.getColor(this@SettingsActivity, R.color.vigie_text))
            setNavigationOnClickListener { finish() }
        }
        root.addView(toolbar, LinearLayout.LayoutParams(-1, -2))

        val scroll = ScrollView(this)
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(Ui.dp(this@SettingsActivity, 16), 0, Ui.dp(this@SettingsActivity, 16), Ui.dp(this@SettingsActivity, 24))
        }
        scroll.addView(content, ViewGroup.LayoutParams(-1, -2))
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))

        content.addView(Ui.sectionLabel(this, "Latence"))
        content.addView(
            Ui.text(
                this,
                "La mémoire tampon absorbe les saccades du Wi-Fi. Plus elle est courte, plus l'image est proche du direct.",
                12f,
                R.color.vigie_text_muted,
            ),
        )

        val group = RadioGroup(this).apply {
            orientation = RadioGroup.VERTICAL
            setPadding(0, Ui.dp(this@SettingsActivity, 6), 0, 0)
        }
        val profiles = listOf(
            Triple("Ultra-réactive", 150, "Réseau filaire, image quasi temps réel"),
            Triple("Équilibrée (conseillée)", 400, "Bon compromis latence / stabilité"),
            Triple("Très stable", 1000, "Liens lents ou instables"),
        )
        profiles.forEach { (label, caching, detail) ->
            val radio = RadioButton(this).apply {
                text = "$label — $detail"
                id = View.generateViewId()
                tag = caching
                setTextColor(ContextCompat.getColor(this@SettingsActivity, R.color.vigie_text))
                textSize = 13.5f
                isChecked = prefs.cachingMillis == caching
                setPadding(0, Ui.dp(this@SettingsActivity, 2), 0, Ui.dp(this@SettingsActivity, 2))
            }
            group.addView(radio)
        }
        group.setOnCheckedChangeListener { _, checkedId ->
            val caching = group.findViewById<RadioButton>(checkedId)?.tag as? Int ?: 400
            prefs.cachingMillis = caching
        }
        content.addView(group, LinearLayout.LayoutParams(-1, -2))

        content.addView(Ui.divider(this), LinearLayout.LayoutParams(-1, -2))

        content.addView(Ui.sectionLabel(this, "Affichage"))
        content.addView(
            switchRow(
                "Décodage matériel",
                "Utilise le décodeur vidéo du téléphone : plus fluide, moins de batterie. À désactiver si l'image reste noire.",
                prefs.hardwareDecoding,
            ) { prefs.hardwareDecoding = it },
        )
        content.addView(
            switchRow(
                "Garder l'écran allumé",
                "L'écran ne s'éteint pas pendant le visionnage.",
                prefs.keepScreenOn,
            ) { prefs.keepScreenOn = it },
        )

        content.addView(Ui.divider(this), LinearLayout.LayoutParams(-1, -2))
        content.addView(Ui.sectionLabel(this, "Application"))
        content.addView(
            Ui.text(
                this,
                "VigieCam ${BuildConfig.VERSION_NAME} — Android ${android.os.Build.VERSION.RELEASE}\n" +
                    "Moteur vidéo : libVLC ${LibVLC.version()}\n" +
                    "Mots de passe chiffrés (Keystore Android) : " +
                    if (Secrets.available()) "oui" else "non",
                12.5f,
                R.color.vigie_text_muted,
            ),
        )
        content.addView(
            Ui.text(
                this,
                "\nLes caméras restent sur le réseau local : renseigne une adresse IP accessible depuis le téléphone " +
                    "(même Wi-Fi, ou VPN vers la maison). Aucune donnée n'est envoyée sur Internet.",
                12.5f,
                R.color.vigie_text_muted,
            ),
        )
    }

    private fun switchRow(
        title: String,
        detail: String,
        checked: Boolean,
        onChange: (Boolean) -> Unit,
    ): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        setPadding(0, Ui.dp(this@SettingsActivity, 10), 0, Ui.dp(this@SettingsActivity, 10))
        val labels = LinearLayout(this@SettingsActivity).apply {
            orientation = LinearLayout.VERTICAL
            addView(Ui.text(this@SettingsActivity, title, 14f, R.color.vigie_text, bold = true))
            addView(
                Ui.text(this@SettingsActivity, detail, 12f, R.color.vigie_text_muted).apply {
                    setPadding(0, Ui.dp(this@SettingsActivity, 2), Ui.dp(this@SettingsActivity, 12), 0)
                },
            )
        }
        addView(labels, LinearLayout.LayoutParams(0, -2, 1f))
        val toggle = MaterialSwitch(this@SettingsActivity).apply {
            isChecked = checked
            setOnCheckedChangeListener { _, value -> onChange(value) }
        }
        addView(toggle, LinearLayout.LayoutParams(-2, -2))
    }
}
