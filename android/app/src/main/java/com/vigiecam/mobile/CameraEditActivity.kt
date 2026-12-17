package com.vigiecam.mobile

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.res.ColorStateList
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.material.appbar.MaterialToolbar
import com.google.android.material.button.MaterialButton
import com.google.android.material.button.MaterialButtonToggleGroup
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout

/** Ajout ou modification d'une caméra. */
class CameraEditActivity : AppCompatActivity() {

    private lateinit var store: CameraStore
    private lateinit var prefs: Prefs
    private var existing: Camera? = null

    private lateinit var nameField: TextInputEditText
    private lateinit var hostField: TextInputEditText
    private lateinit var portField: TextInputEditText
    private lateinit var userField: TextInputEditText
    private lateinit var passwordField: TextInputEditText
    private lateinit var channelField: TextInputEditText
    private lateinit var customField: TextInputEditText
    private lateinit var customLayout: TextInputLayout
    private lateinit var channelLayout: TextInputLayout
    private lateinit var brandField: TextInputEditText
    private lateinit var noteView: android.widget.TextView
    private lateinit var urlView: android.widget.TextView
    private lateinit var streamGroup: MaterialButtonToggleGroup
    private lateinit var transportGroup: MaterialButtonToggleGroup

    private var brandIndex = 0
    private var updating = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = CameraStore(this)
        prefs = Prefs(this)

        val id = intent.getStringExtra(EXTRA_CAMERA_ID)
        existing = id?.let { wanted -> store.load().firstOrNull { it.id == wanted } }

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_bg))
        }
        setContentView(root)
        Ui.applySystemBarsPadding(root)

        val title = if (existing == null) "Nouvelle caméra" else "Modifier la caméra"
        val toolbar = MaterialToolbar(this).apply {
            setTitle(title)
            setTitleTextColor(ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_text))
            setBackgroundColor(ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_bg))
            setNavigationIcon(R.drawable.ic_close)
            setNavigationIconTint(ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_text))
            setNavigationOnClickListener { finish() }
        }
        root.addView(toolbar, LinearLayout.LayoutParams(-1, -2))

        val scroll = ScrollView(this)
        val form = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(4), dp(16), dp(28))
        }
        scroll.addView(form, ViewGroup.LayoutParams(-1, -2))
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))

        nameField = form.field("Nom", "Caméra du portail", false)
        form.addView(brandPicker(), LinearLayout.LayoutParams(-1, -2))
        noteView = Ui.text(this, "", 12f, R.color.vigie_text_muted).apply {
            setPadding(dp(2), dp(6), dp(2), dp(2))
        }
        form.addView(noteView, LinearLayout.LayoutParams(-1, -2))

        hostField = form.field("Adresse IP ou hôte", "192.168.1.64", false).apply {
            inputType = InputType.TYPE_CLASS_TEXT
        }
        portField = form.field("Port", "554", false).apply {
            inputType = InputType.TYPE_CLASS_NUMBER
        }
        userField = form.field("Utilisateur", "admin", false)
        passwordField = form.field("Mot de passe", "", true)

        channelLayout = form.fieldLayout("Canal (NVR / DVR)", "1")
        channelField = channelLayout.editText as TextInputEditText
        channelField.inputType = InputType.TYPE_CLASS_NUMBER
        form.addView(channelLayout, LinearLayout.LayoutParams(-1, -2))

        customLayout = form.fieldLayout("URL personnalisée", "rtsp://{user}:{password}@{host}:{port}/…")
        customField = customLayout.editText as TextInputEditText
        customField.inputType = InputType.TYPE_TEXT_VARIATION_URI
        form.addView(customLayout, LinearLayout.LayoutParams(-1, -2))

        form.addView(Ui.sectionLabel(this, "Flux"))
        streamGroup = toggleGroup(listOf("Principal", "Secondaire"))
        form.addView(streamGroup, LinearLayout.LayoutParams(-2, -2))

        form.addView(Ui.sectionLabel(this, "Transport"))
        transportGroup = toggleGroup(listOf("TCP", "UDP"))
        form.addView(transportGroup, LinearLayout.LayoutParams(-2, -2))

        form.addView(Ui.divider(this), LinearLayout.LayoutParams(-1, -2))

        urlView = Ui.text(this, "", 11.5f, R.color.vigie_text_muted).apply {
            typeface = android.graphics.Typeface.MONOSPACE
            setTextIsSelectable(true)
            setPadding(0, dp(4), 0, dp(6))
        }
        form.addView(urlView, LinearLayout.LayoutParams(-1, -2))

        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val test = MaterialButton(this).apply {
            text = "Tester le flux"
            setOnClickListener { testStream() }
        }
        actions.addView(test, LinearLayout.LayoutParams(0, -2, 1f))
        val save = MaterialButton(this).apply {
            text = "Enregistrer"
            setOnClickListener { save() }
        }
        actions.addView(save, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = dp(8) })
        form.addView(actions, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6) })

        existing?.let { camera ->
            val remove = MaterialButton(this).apply {
                text = "Supprimer cette caméra"
                setOnClickListener { confirmDelete(camera) }
            }
            form.addView(remove, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) })
        }

        fillFromExisting()
        wireChanges()
        updateUrlPreview()
    }

    private fun dp(value: Int): Int = Ui.dp(this, value)

    // ----- construction des champs -------------------------------------------
    /** Champ encadré homogène, réglé à la main (aucun style XML à charger). */
    private fun outlinedField(hint: String): TextInputLayout =
        TextInputLayout(this).apply {
            boxBackgroundMode = TextInputLayout.BOX_BACKGROUND_OUTLINE
            this.hint = hint
            boxBackgroundColor = ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_surface)
            boxStrokeColor = ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_accent)
            setBoxCornerRadii(
                dp(10).toFloat(),
                dp(10).toFloat(),
                dp(10).toFloat(),
                dp(10).toFloat(),
            )
            setPadding(0, dp(4), 0, 0)
        }

    private fun LinearLayout.fieldLayout(hint: String, placeholder: String): TextInputLayout {
        val layout = outlinedField(hint)
        layout.placeholderText = placeholder
        val edit = TextInputEditText(context).apply {
            setTextColor(ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_text))
        }
        layout.addView(edit, LinearLayout.LayoutParams(-1, -2))
        return layout
    }

    private fun LinearLayout.field(
        hint: String,
        placeholder: String,
        isPassword: Boolean,
    ): TextInputEditText {
        val layout = fieldLayout(hint, if (isPassword) "" else placeholder)
        if (isPassword) layout.endIconMode = TextInputLayout.END_ICON_PASSWORD_TOGGLE
        addView(layout, LinearLayout.LayoutParams(-1, -2))
        return layout.editText as TextInputEditText
    }

    /**
     * Sélecteur de marque : un champ qu'on ne peut pas éditer au clavier, et qui
     * ouvre la liste complète au moindre appui (champ, icône ou cadre).
     *
     * Un `AutoCompleteTextView` ne déroule sa liste que pendant la frappe : avec
     * un `inputType` nul, aucun appui n'ouvrait quoi que ce soit. Une boîte de
     * dialogue, elle, répond toujours, même sans clavier.
     */
    private fun brandPicker(): TextInputLayout {
        val layout = outlinedField("Marque / modèle")
        // Icône « menu déroulant » dessinée à la main : le mode exposé de Material
        // exige un AutoCompleteTextView et lève une exception sinon.
        layout.endIconMode = TextInputLayout.END_ICON_CUSTOM
        layout.setEndIconDrawable(R.drawable.ic_expand_more)
        layout.setEndIconTintList(
            ColorStateList.valueOf(
                ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_text_muted),
            ),
        )
        layout.setEndIconOnClickListener { showBrandDialog() }
        val view = TextInputEditText(this).apply {
            inputType = InputType.TYPE_NULL
            isFocusable = false
            isClickable = true
            isCursorVisible = false
            setTextColor(ContextCompat.getColor(this@CameraEditActivity, R.color.vigie_text))
            setText(Brands.ALL.first().label)
            setOnClickListener { showBrandDialog() }
        }
        layout.addView(view, LinearLayout.LayoutParams(-1, -2))
        layout.setOnClickListener { showBrandDialog() }
        brandField = view
        return layout
    }

    /** Liste des marques, avec la sélection courante cochée. */
    private fun showBrandDialog() {
        val labels = Brands.ALL.map { it.label }.toTypedArray()
        AlertDialog.Builder(this)
            .setTitle("Marque / modèle")
            .setSingleChoiceItems(labels, brandIndex) { dialog, which ->
                brandIndex = which
                applyBrandSelection()
                dialog.dismiss()
            }
            .setNegativeButton("Annuler", null)
            .show()
    }

    private fun toggleGroup(labels: List<String>): MaterialButtonToggleGroup {
        val group = MaterialButtonToggleGroup(this).apply {
            isSingleSelection = true
            isSelectionRequired = true
        }
        labels.forEachIndexed { index, label ->
            val button = MaterialButton(
                this,
                null,
                com.google.android.material.R.attr.materialButtonOutlinedStyle,
            ).apply {
                text = label
                id = View.generateViewId()
                tag = index
                setPadding(dp(18), dp(6), dp(18), dp(6))
                minWidth = 0
                minimumWidth = 0
            }
            group.addView(
                button,
                LinearLayout.LayoutParams(-2, -2).apply {
                    marginEnd = dp(8)
                    topMargin = dp(4)
                },
            )
        }
        group.check(group.getChildAt(0).id)
        return group
    }

    private fun applyBrandSelection() {
        val brand = Brands.ALL[brandIndex]
        if (::brandField.isInitialized) brandField.setText(brand.label)
        noteView.text = brand.note
        noteView.visibility = if (brand.note.isEmpty()) View.GONE else View.VISIBLE
        channelLayout.visibility = if (brand.supportsChannel) View.VISIBLE else View.GONE
        customLayout.visibility = if (brand.isCustom) View.VISIBLE else View.GONE
        if (updating) return
        if (!brand.isCustom) {
            portField.setText(brand.defaultPort.toString())
            customField.setText("")
        }
        updateUrlPreview()
    }

    // ----- contenu existant --------------------------------------------------
    private fun fillFromExisting() {
        val camera = existing
        if (camera == null) {
            brandIndex = 0
            applyBrandSelection()
            return
        }
        updating = true
        nameField.setText(camera.name)
        brandIndex = Brands.ALL.indexOfFirst { it.key == camera.brand }.coerceAtLeast(0)
        hostField.setText(camera.host)
        portField.setText(camera.port.toString())
        userField.setText(camera.username)
        passwordField.setText(camera.password)
        channelField.setText(camera.channel.toString())
        customField.setText(camera.customUrl)
        streamGroup.check(streamGroup.getChildAt(if (camera.stream == STREAM_SUB) 1 else 0).id)
        transportGroup.check(
            transportGroup.getChildAt(if (camera.transport == "udp") 1 else 0).id,
        )
        updating = false
        applyBrandSelection()
    }

    private fun wireChanges() {
        val watcher = object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) =
                updateUrlPreview()

            override fun afterTextChanged(s: android.text.Editable?) = Unit
        }
        listOf(hostField, portField, userField, passwordField, channelField, customField)
            .forEach { it.addTextChangedListener(watcher) }
        streamGroup.addOnButtonCheckedListener { _, _, _ -> updateUrlPreview() }
        transportGroup.addOnButtonCheckedListener { _, _, _ -> updateUrlPreview() }
    }

    private fun selectedIndex(group: MaterialButtonToggleGroup): Int =
        (group.findViewById<View>(group.checkedButtonId)?.tag as? Int) ?: 0

    private fun cameraFromForm(): Camera {
        val brand = Brands.ALL[brandIndex]
        return Camera(
            id = existing?.id ?: Camera().id,
            name = nameField.text?.toString()?.trim().orEmpty(),
            brand = brand.key,
            host = hostField.text?.toString()?.trim().orEmpty(),
            port = portField.text?.toString()?.toIntOrNull() ?: brand.defaultPort,
            username = userField.text?.toString().orEmpty(),
            password = passwordField.text?.toString().orEmpty(),
            channel = channelField.text?.toString()?.toIntOrNull() ?: 1,
            stream = if (selectedIndex(streamGroup) == 1) STREAM_SUB else STREAM_MAIN,
            transport = if (selectedIndex(transportGroup) == 1) "udp" else "tcp",
            customUrl = customField.text?.toString().orEmpty(),
        )
    }

    private fun updateUrlPreview() {
        val url = Rtsp.buildUrl(cameraFromForm())
        urlView.text = if (url.isEmpty()) "Renseigne l'adresse pour voir l'URL RTSP." else Rtsp.maskCredentials(url)
        urlView.setTextColor(
            ContextCompat.getColor(
                this,
                if (url.isEmpty()) R.color.vigie_text_muted else R.color.vigie_text,
            ),
        )
        urlView.setOnClickListener { copyUrl(url) }
    }

    private fun copyUrl(url: String) {
        if (url.isEmpty()) return
        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText("URL RTSP", url))
        Toast.makeText(this, "URL copiée", Toast.LENGTH_SHORT).show()
    }

    // ----- actions -----------------------------------------------------------
    private fun testStream() {
        val camera = cameraFromForm()
        val problems = Rtsp.validate(camera)
        if (problems.isNotEmpty()) {
            Toast.makeText(this, problems.first(), Toast.LENGTH_LONG).show()
            return
        }
        PlayerDialog(this, camera, prefs).show()
    }

    private fun save() {
        val camera = cameraFromForm()
        if (camera.name.isBlank()) {
            nameField.error = "Donne un nom à la caméra"
            return
        }
        val problems = Rtsp.validate(camera)
        if (problems.isNotEmpty()) {
            Toast.makeText(this, problems.first(), Toast.LENGTH_LONG).show()
            return
        }
        val cameras = store.load()
        val index = cameras.indexOfFirst { it.id == camera.id }
        if (index >= 0) cameras[index] = camera else cameras.add(camera)
        if (!store.save(cameras)) {
            Toast.makeText(this, "Enregistrement impossible", Toast.LENGTH_LONG).show()
            return
        }
        Toast.makeText(this, "Caméra enregistrée", Toast.LENGTH_SHORT).show()
        finish()
    }

    private fun confirmDelete(camera: Camera) {
        AlertDialog.Builder(this)
            .setTitle("Supprimer « ${camera.displayName} » ?")
            .setNegativeButton("Annuler", null)
            .setPositiveButton("Supprimer") { _, _ ->
                store.save(store.load().filter { it.id != camera.id })
                finish()
            }
            .show()
    }

    companion object {
        const val EXTRA_CAMERA_ID = "camera_id"
    }
}
