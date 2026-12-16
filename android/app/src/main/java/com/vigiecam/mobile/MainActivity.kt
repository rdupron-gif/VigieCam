package com.vigiecam.mobile

import android.content.Intent
import android.os.Bundle
import android.view.Gravity
import android.view.MenuItem
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.ScrollView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.material.appbar.MaterialToolbar
import com.google.android.material.floatingactionbutton.ExtendedFloatingActionButton

/** Écran principal : mosaïque des caméras (jusqu'à 4 flux simultanés). */
class MainActivity : AppCompatActivity() {

    private lateinit var store: CameraStore
    private lateinit var prefs: Prefs
    private lateinit var content: LinearLayout
    private lateinit var empty: LinearLayout
    private lateinit var scroll: ScrollView

    private val cameras = mutableListOf<Camera>()
    private val tiles = mutableListOf<CameraTile>()

    private val maxLiveTiles = 4

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = CameraStore(this)
        prefs = Prefs(this)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(ContextCompat.getColor(this@MainActivity, R.color.vigie_bg))
        }
        setContentView(root)
        Ui.applySystemBarsPadding(root)

        val toolbar = MaterialToolbar(this).apply {
            title = "VigieCam"
            setTitleTextColor(ContextCompat.getColor(this@MainActivity, R.color.vigie_text))
            setBackgroundColor(ContextCompat.getColor(this@MainActivity, R.color.vigie_bg))
            inflateMenu(R.menu.menu_main)
            setOnMenuItemClickListener { item -> onMenu(item) }
        }
        root.addView(toolbar, LinearLayout.LayoutParams(-1, -2))

        scroll = ScrollView(this).apply { isFillViewport = true }
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(
                Ui.dp(this@MainActivity, 12),
                Ui.dp(this@MainActivity, 8),
                Ui.dp(this@MainActivity, 12),
                Ui.dp(this@MainActivity, 96),
            )
        }
        scroll.addView(content, ViewGroup.LayoutParams(-1, -2))
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))

        empty = buildEmptyState()
        root.addView(empty, LinearLayout.LayoutParams(-1, 0, 1f))

        val add = ExtendedFloatingActionButton(this).apply {
            text = "Caméra"
            icon = ContextCompat.getDrawable(this@MainActivity, R.drawable.ic_add)
            setOnClickListener { openEditor(null) }
        }
        root.addView(
            add,
            LinearLayout.LayoutParams(-2, -2).apply {
                gravity = Gravity.END or Gravity.BOTTOM
                setMargins(0, 0, Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 20))
            },
        )
    }

    private fun onMenu(item: MenuItem): Boolean = when (item.itemId) {
        R.id.action_settings -> {
            startActivity(Intent(this, SettingsActivity::class.java))
            true
        }

        R.id.action_refresh -> {
            refresh()
            true
        }

        R.id.action_about -> {
            showAbout()
            true
        }

        else -> false
    }

    private fun buildEmptyState(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        setPadding(
            Ui.dp(this@MainActivity, 28),
            0,
            Ui.dp(this@MainActivity, 28),
            Ui.dp(this@MainActivity, 96),
        )
        addView(Ui.text(this@MainActivity, "Aucune caméra", 18f, R.color.vigie_text, bold = true))
        addView(
            Ui.text(
                this@MainActivity,
                "Ajoute ta première caméra : Hikvision, Dahua, TP-Link Tapo…",
                13f,
                R.color.vigie_text_muted,
            ).apply {
                gravity = Gravity.CENTER
                setPadding(0, Ui.dp(this@MainActivity, 8), 0, Ui.dp(this@MainActivity, 18))
            },
        )
        addView(
            com.google.android.material.button.MaterialButton(this@MainActivity).apply {
                text = "Ajouter une caméra"
                setOnClickListener { openEditor(null) }
            },
            LinearLayout.LayoutParams(-2, -2),
        )
        visibility = View.GONE
    }

    override fun onStart() {
        super.onStart()
        refresh()
    }

    override fun onStop() {
        tiles.forEach { it.stop() }
        super.onStop()
    }

    override fun onDestroy() {
        tiles.forEach { it.release() }
        super.onDestroy()
    }

    private fun refresh() {
        cameras.clear()
        cameras.addAll(store.load())
        tiles.forEach { it.release() }
        tiles.clear()
        content.removeAllViews()

        val visible = cameras.filter { it.enabled }
        empty.visibility = if (visible.isEmpty()) View.VISIBLE else View.GONE
        scroll.visibility = if (visible.isEmpty()) View.GONE else View.VISIBLE

        val gap = Ui.dp(this, 10)
        var row: LinearLayout? = null
        visible.forEachIndexed { index, camera ->
            if (index % 2 == 0) {
                row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
                content.addView(
                    row,
                    LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = gap },
                )
            }
            val holder = AspectFrameLayout(this)
            val params = LinearLayout.LayoutParams(0, -2, 1f).apply {
                marginEnd = if (index % 2 == 0) gap / 2 else 0
                marginStart = if (index % 2 == 0) 0 else gap / 2
            }
            row?.addView(holder, params)

            val tile = CameraTile(this)
            holder.addView(tile, ViewGroup.LayoutParams(-1, -1))
            tiles.add(tile)

            tile.onOpen = { openFullscreen(it) }
            tile.onMenu = { item, anchor -> showTileMenu(item, anchor) }

            if (index < maxLiveTiles) {
                tile.start(camera, prefs)
            } else {
                // Au-delà de 4 flux simultanés, la vignette devient une affiche cliquable.
                tile.showPlaceholder(camera, "Toucher pour lire")
            }
        }
    }

    private fun showTileMenu(camera: Camera, anchor: View) {
        val popup = PopupMenu(this, anchor)
        popup.menu.add(0, 1, 0, "Plein écran")
        popup.menu.add(0, 2, 1, "Modifier")
        popup.menu.add(0, 3, 2, "Supprimer")
        popup.setOnMenuItemClickListener { item ->
            when (item.itemId) {
                1 -> openFullscreen(camera)
                2 -> openEditor(camera)
                3 -> confirmDelete(camera)
                else -> Unit
            }
            true
        }
        popup.show()
    }

    private fun confirmDelete(camera: Camera) {
        AlertDialog.Builder(this)
            .setTitle("Supprimer « ${camera.displayName} » ?")
            .setMessage("La caméra sera retirée de la liste. Le flux n'est pas modifié.")
            .setNegativeButton("Annuler", null)
            .setPositiveButton("Supprimer") { _, _ ->
                store.save(cameras.filter { it.id != camera.id })
                refresh()
            }
            .show()
    }

    private fun openFullscreen(camera: Camera) {
        startActivity(
            Intent(this, PlayerActivity::class.java)
                .putExtra(PlayerActivity.EXTRA_CAMERA_ID, camera.id),
        )
    }

    private fun openEditor(camera: Camera?) {
        startActivity(
            Intent(this, CameraEditActivity::class.java)
                .putExtra(CameraEditActivity.EXTRA_CAMERA_ID, camera?.id),
        )
    }

    private fun showAbout() {
        AlertDialog.Builder(this)
            .setTitle("VigieCam ${BuildConfig.VERSION_NAME}")
            .setMessage(
                "Visualisation de caméras RTSP.\n\n" +
                    "Moteur : libVLC " + org.videolan.libvlc.LibVLC.version() + "\n" +
                    "Les mots de passe sont chiffrés par le Keystore Android.\n" +
                    "Aucune donnée ne quitte le téléphone.",
            )
            .setPositiveButton("Fermer", null)
            .show()
    }
}
