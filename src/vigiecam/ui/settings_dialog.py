"""Fenêtre des réglages globaux de VigieCam."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import autostart, paths
from .. import layouts
from ..models import LATENCY_PROFILES, VOUT_MODULES, Settings
from .widgets import divider, hint_label


class SettingsDialog(QDialog):
    """Réglages de lecture, de mosaïque, de fenêtre et de captures."""

    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._result = settings
        self.setWindowTitle("Réglages de VigieCam")
        self.setMinimumWidth(560)
        self.setModal(True)
        self._build_ui()
        self._load(settings)

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(14)

        # --- lecture
        playback = QGroupBox("Lecture des flux")
        playback_form = QFormLayout(playback)
        playback_form.setSpacing(9)

        self._latency = QComboBox()
        for key, profile in LATENCY_PROFILES.items():
            self._latency.addItem(profile["label"], key)
        self._latency.currentIndexChanged.connect(self._update_latency_hint)
        playback_form.addRow("Réactivité", self._latency)

        self._latency_hint = hint_label("")
        playback_form.addRow("", self._latency_hint)

        self._hardware = QCheckBox("Utiliser le décodage matériel (GPU)")
        playback_form.addRow("", self._hardware)

        self._vout = QComboBox()
        for key, label in VOUT_MODULES.items():
            self._vout.addItem(label, key)
        playback_form.addRow("Moteur d'affichage", self._vout)
        playback_form.addRow("", hint_label(
            "À modifier seulement si les vignettes restent noires : session distante (RDP), "
            "pilote graphique ancien ou machine virtuelle."
        ))

        self._mute_all = QCheckBox("Démarrer avec le son coupé")
        playback_form.addRow("", self._mute_all)
        root.addWidget(playback)

        # --- mosaïque
        grid_box = QGroupBox("Mosaïque")
        grid_form = QFormLayout(grid_box)
        grid_form.setSpacing(9)

        self._layout = QComboBox()
        for arrangement in layouts.ARRANGEMENTS:
            self._layout.addItem(f"{arrangement.label}  ({arrangement.cameras})", arrangement.key)
        grid_form.addRow("Disposition par défaut", self._layout)
        grid_form.addRow("", hint_label(
            "Les traits entre les vignettes se font glisser à la souris : la taille de chaque "
            "caméra se règle à la main, disposition par disposition."
        ))

        rotate_row = QWidget()
        rotate_layout = QHBoxLayout(rotate_row)
        rotate_layout.setContentsMargins(0, 0, 0, 0)
        rotate_layout.setSpacing(8)
        self._rotate = QCheckBox("Rotation automatique toutes les")
        self._rotate_seconds = QSpinBox()
        self._rotate_seconds.setRange(5, 3600)
        self._rotate_seconds.setSuffix(" s")
        self._rotate_seconds.setFixedWidth(92)
        self._rotate.toggled.connect(self._rotate_seconds.setEnabled)
        rotate_layout.addWidget(self._rotate)
        rotate_layout.addWidget(self._rotate_seconds)
        rotate_layout.addStretch(1)
        grid_form.addRow("Pages", rotate_row)
        root.addWidget(grid_box)

        # --- fenêtre
        window_box = QGroupBox("Fenêtre et démarrage")
        window_layout = QVBoxLayout(window_box)
        window_layout.setSpacing(7)
        self._on_top = QCheckBox("Toujours au premier plan")
        self._tray = QCheckBox("Réduire dans la zone de notification à la fermeture")
        self._start_minimized = QCheckBox("Démarrer minimisée")
        self._autostart = QCheckBox("Lancer VigieCam à l'ouverture de session")
        self._autostart.setEnabled(autostart.is_supported())
        for widget in (self._on_top, self._tray, self._start_minimized, self._autostart):
            window_layout.addWidget(widget)
        root.addWidget(window_box)

        # --- captures
        capture_box = QGroupBox("Captures d'écran")
        capture_layout = QHBoxLayout(capture_box)
        capture_layout.setSpacing(8)
        self._snapshot_dir = QLineEdit()
        self._snapshot_dir.setPlaceholderText(str(paths.default_snapshot_dir()))
        browse = QPushButton("Choisir…")
        browse.clicked.connect(self._choose_snapshot_dir)
        run_dir = QPushButton("Ouvrir")
        run_dir.clicked.connect(self._open_snapshot_dir)
        capture_layout.addWidget(self._snapshot_dir, 1)
        capture_layout.addWidget(browse)
        capture_layout.addWidget(run_dir)
        root.addWidget(capture_box)

        root.addWidget(divider(vertical=False))

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Annuler")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Enregistrer")
        save.setProperty("variant", "primary")
        save.setDefault(True)
        save.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        root.addLayout(buttons)

    # ------------------------------------------------------------------
    def _load(self, settings: Settings) -> None:
        self._latency.setCurrentIndex(max(0, self._latency.findData(settings.latency)))
        self._update_latency_hint()
        self._hardware.setChecked(settings.hardware_decode)
        self._vout.setCurrentIndex(max(0, self._vout.findData(settings.vout)))
        self._mute_all.setChecked(settings.mute_all)
        self._layout.setCurrentIndex(max(0, self._layout.findData(settings.layout)))
        self._rotate.setChecked(settings.rotate_pages)
        self._rotate_seconds.setValue(max(5, settings.rotate_seconds))
        self._rotate_seconds.setEnabled(settings.rotate_pages)
        self._on_top.setChecked(settings.always_on_top)
        self._tray.setChecked(settings.close_to_tray)
        self._start_minimized.setChecked(settings.start_minimized)
        self._autostart.setChecked(settings.autostart if autostart.is_supported() else False)
        self._snapshot_dir.setText(settings.snapshot_dir)

    def _update_latency_hint(self) -> None:
        key = str(self._latency.currentData())
        profile = LATENCY_PROFILES.get(key, LATENCY_PROFILES["balanced"])
        self._latency_hint.setText(f"{profile['detail']} (tampon {profile['caching']} ms)")

    def _choose_snapshot_dir(self) -> None:
        start = self._snapshot_dir.text() or str(paths.default_snapshot_dir())
        chosen = QFileDialog.getExistingDirectory(self, "Dossier des captures", start)
        if chosen:
            self._snapshot_dir.setText(chosen)

    def _open_snapshot_dir(self) -> None:
        directory = Path(self._snapshot_dir.text() or paths.default_snapshot_dir())
        directory.mkdir(parents=True, exist_ok=True)
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl

        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    def _save(self) -> None:
        wanted_autostart = self._autostart.isChecked() and autostart.is_supported()
        if wanted_autostart != autostart.is_enabled():
            effective = autostart.set_enabled(wanted_autostart)
            if effective != wanted_autostart:
                QMessageBox.warning(
                    self,
                    "Démarrage automatique",
                    "Windows n'a pas autorisé la modification du démarrage automatique.",
                )

        self._result = Settings(
            layout=str(self._layout.currentData()),
            latency=str(self._latency.currentData()),
            hardware_decode=self._hardware.isChecked(),
            vout=str(self._vout.currentData()),
            rotate_pages=self._rotate.isChecked(),
            rotate_seconds=max(5, self._rotate_seconds.value()),
            always_on_top=self._on_top.isChecked(),
            close_to_tray=self._tray.isChecked(),
            start_minimized=self._start_minimized.isChecked(),
            autostart=autostart.is_enabled(),
            mute_all=self._mute_all.isChecked(),
            snapshot_dir=self._snapshot_dir.text().strip(),
            window_geometry=self._settings.window_geometry,
            last_page=self._settings.last_page,
            mosaic_state=dict(self._settings.mosaic_state),
        )
        self.accept()

    def result_settings(self) -> Settings:
        return self._result
