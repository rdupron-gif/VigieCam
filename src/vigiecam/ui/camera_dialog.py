"""Boîte de dialogue d'ajout / modification d'une caméra, avec aperçu du flux en direct."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import brands, rtsp
from ..models import Camera, Settings
from ..vlc_backend import STATUS_CONNECTING, STATUS_ERROR, STATUS_PLAYING, CameraPlayer, VlcEngine
from . import icons, theme
from .camera_tile import VideoSurface
from .widgets import divider, hint_label, icon_button, set_button_icon

STREAM_LABELS = {"main": "Principal (haute qualité)", "sub": "Secondaire (léger)"}
TRANSPORT_LABELS = {"tcp": "TCP (recommandé)", "udp": "UDP"}


class CameraDialog(QDialog):
    """Saisie guidée d'une caméra : gabarit de marque, URL calculée et test vidéo."""

    def __init__(
        self,
        engine: VlcEngine,
        settings: Settings,
        camera: Camera | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._settings = settings
        self._original = camera
        self._player: CameraPlayer | None = None

        self.setWindowTitle("Modifier la caméra" if camera else "Ajouter une caméra")
        self.setMinimumWidth(880)
        self.setModal(True)

        self._build_ui()
        self._load(camera)
        self._sync_brand_fields()
        self._refresh_url()

    # ----- construction ---------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(12)

        columns = QHBoxLayout()
        columns.setSpacing(16)

        # ---- colonne formulaire
        form_container = QWidget(self)
        form = QFormLayout(form_container)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(9)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self._name = QLineEdit()
        self._name.setPlaceholderText("Entrée, Jardin, Portail…")
        form.addRow("Nom", self._name)

        self._brand = QComboBox()
        for key, label in brands.labels():
            self._brand.addItem(label, key)
        self._brand.currentIndexChanged.connect(self._sync_brand_fields)
        form.addRow("Marque", self._brand)

        address_row = QWidget()
        address_layout = QHBoxLayout(address_row)
        address_layout.setContentsMargins(0, 0, 0, 0)
        address_layout.setSpacing(8)
        self._host = QLineEdit()
        self._host.setPlaceholderText("192.168.1.64")
        self._port = QSpinBox()
        self._port.setRange(1, 65535)
        self._port.setValue(554)
        self._port.setFixedWidth(86)
        address_layout.addWidget(self._host, 1)
        address_layout.addWidget(QLabel("Port"))
        address_layout.addWidget(self._port)
        form.addRow("Adresse", address_row)

        self._channel = QSpinBox()
        self._channel.setRange(1, 256)
        self._channel.setFixedWidth(86)
        self._channel.setToolTip("Numéro de canal sur un NVR/DVR (1 = première caméra).")
        self._channel_row = QWidget()
        channel_layout = QHBoxLayout(self._channel_row)
        channel_layout.setContentsMargins(0, 0, 0, 0)
        channel_layout.setSpacing(8)
        channel_layout.addWidget(self._channel)
        channel_layout.addWidget(hint_label("Canal sur un NVR/DVR"), 1)
        form.addRow("Canal", self._channel_row)

        self._username = QLineEdit()
        self._username.setPlaceholderText("admin")
        form.addRow("Utilisateur", self._username)

        self._password = QLineEdit()
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._btn_eye = icon_button("eye", "Afficher le mot de passe", size=16)
        self._btn_eye.setCheckable(True)
        self._btn_eye.clicked.connect(self._toggle_password_visibility)
        password_row = QWidget()
        password_layout = QHBoxLayout(password_row)
        password_layout.setContentsMargins(0, 0, 0, 0)
        password_layout.setSpacing(6)
        password_layout.addWidget(self._password, 1)
        password_layout.addWidget(self._btn_eye)
        form.addRow("Mot de passe", password_row)

        self._stream = QComboBox()
        for key, label in STREAM_LABELS.items():
            self._stream.addItem(label, key)
        form.addRow("Flux", self._stream)

        self._transport = QComboBox()
        for key, label in TRANSPORT_LABELS.items():
            self._transport.addItem(label, key)
        self._transport.setToolTip("TCP traverse mieux les routeurs et les pare-feu ; UDP peut réduire la latence.")
        form.addRow("Transport", self._transport)

        self._custom_url = QLineEdit()
        self._custom_url.setPlaceholderText(
            "rtsp://{user}:{password}@{host}:{port}/cam/realmonitor?channel={channel}&subtype=0"
        )
        self._custom_url.textChanged.connect(self._refresh_url)
        self._custom_label = QLabel("URL du flux")
        form.addRow(self._custom_label, self._custom_url)

        self._note = hint_label("")
        form.addRow("", self._note)

        columns.addWidget(form_container, 3)

        # ---- colonne aperçu
        preview_container = QWidget(self)
        preview_layout = QVBoxLayout(preview_container)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(8)

        preview_header = QLabel("Aperçu du flux")
        font = preview_header.font()
        font.setWeight(font.Weight.DemiBold)
        preview_header.setFont(font)

        self._surface = VideoSurface()
        self._surface.setMinimumSize(420, 236)
        self._surface.setStyleSheet("background: #05070b; border: 1px solid #242c3a; border-radius: 9px;")

        self._preview_status = QLabel("Clique sur « Tester le flux » pour vérifier l'image.")
        self._preview_status.setWordWrap(True)
        self._preview_status.setProperty("role", "hint")

        self._btn_test = QPushButton("  Tester le flux")
        self._btn_test.setIcon(icons.icon("play", theme.TEXT, 15))
        self._btn_test.clicked.connect(self._toggle_preview)

        preview_layout.addWidget(preview_header)
        preview_layout.addWidget(self._surface, 1)
        preview_layout.addWidget(self._preview_status)
        preview_layout.addWidget(self._btn_test)

        columns.addWidget(preview_container, 4)
        root.addLayout(columns)

        # ---- URL calculée
        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self._url_field = QLineEdit()
        self._url_field.setReadOnly(True)
        self._url_field.setCursorPosition(0)
        url_row.addWidget(QLabel("URL RTSP"))
        url_row.addWidget(self._url_field, 1)
        self._btn_copy = icon_button("import", "Copier l'URL (utile pour Frigate ou go2rtc)", size=16)
        self._btn_copy.clicked.connect(self._copy_url)
        url_row.addWidget(self._btn_copy)
        root.addLayout(url_row)

        root.addWidget(divider(vertical=False))

        # ---- boutons
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        btn_cancel = QPushButton("Annuler")
        btn_cancel.clicked.connect(self.reject)
        self._btn_save = QPushButton("Enregistrer")
        self._btn_save.setProperty("variant", "primary")
        self._btn_save.setDefault(True)
        self._btn_save.clicked.connect(self._save)
        buttons.addWidget(btn_cancel)
        buttons.addWidget(self._btn_save)
        root.addLayout(buttons)

    # ----- chargement -----------------------------------------------------
    def _load(self, camera: Camera | None) -> None:
        camera = camera or Camera(brand="hikvision", port=554, channel=1)
        self._name.setText(camera.name)
        index = self._brand.findData(camera.brand)
        self._brand.setCurrentIndex(max(0, index))
        self._host.setText(camera.host)
        self._port.setValue(int(camera.port or brands.get(camera.brand).default_port or 554))
        self._channel.setValue(max(1, int(camera.channel or 1)))
        self._username.setText(camera.username)
        self._password.setText(camera.password)
        self._stream.setCurrentIndex(max(0, self._stream.findData(camera.stream)))
        self._transport.setCurrentIndex(max(0, self._transport.findData(camera.transport)))
        self._custom_url.setText(camera.custom_url)

    def _sync_brand_fields(self) -> None:
        brand = brands.get(self._brand.currentData())
        custom = brand.is_custom
        self._custom_url.setVisible(custom)
        self._custom_label.setVisible(custom)
        self._note.setVisible(bool(brand.note))
        self._note.setText(brand.note)
        self._note.setStyleSheet(f"color: {theme.MUTED}; font-size: 8.5pt;")
        self._channel_row.setEnabled(brand.supports_channel)
        self._stream.setEnabled(bool(brand.sub_path))
        if self._port.value() in {b.default_port for b in brands.BRANDS} and brand.default_port:
            self._port.setValue(brand.default_port)
        self._refresh_url()

    # ----- valeurs --------------------------------------------------------
    def _stream_value(self) -> str:
        if brands.get(self._brand.currentData()).is_custom:
            return "main"
        return str(self._stream.currentData() or "main")

    def current_camera(self) -> Camera:
        base = self._original.copy() if self._original else Camera()
        base.name = self._name.text().strip()
        base.brand = str(self._brand.currentData())
        base.host = self._host.text().strip()
        base.port = int(self._port.value())
        base.channel = int(self._channel.value())
        base.username = self._username.text().strip()
        base.password = self._password.text()
        base.stream = self._stream_value()
        base.transport = str(self._transport.currentData())
        base.custom_url = self._custom_url.text().strip()
        return base

    def _refresh_url(self) -> None:
        url = rtsp.build_url(self.current_camera())
        self._url_field.setText(url)
        self._url_field.setCursorPosition(0)

    # ----- actions --------------------------------------------------------
    def _toggle_password_visibility(self) -> None:
        visible = self._btn_eye.isChecked()
        self._password.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)
        set_button_icon(self._btn_eye, "eye-off" if visible else "eye")

    def _copy_url(self) -> None:
        QGuiApplication.clipboard().setText(self._url_field.text())
        self._preview_status.setText("URL copiée dans le presse-papiers.")
        self._preview_status.setStyleSheet(f"color: {theme.LIVE};")

    def _toggle_preview(self) -> None:
        if self._player is not None:
            self._stop_preview()
            return
        candidate = self.current_camera()
        problems = rtsp.validate(candidate)
        if problems:
            self._set_preview_message(" ".join(problems), theme.ERROR)
            return
        if not self._engine.available:
            self._set_preview_message(self._engine.error or "libVLC indisponible.", theme.ERROR)
            return

        self._player = CameraPlayer(self._engine)
        self._player.status_changed.connect(self._on_preview_status)
        self._player.attach(int(self._surface.winId()))
        self._player.start(candidate, self._settings)
        self._surface.set_live(True)
        self._btn_test.setText("  Arrêter le test")
        self._btn_test.setIcon(icons.icon("pause", theme.TEXT, 15))
        self._set_preview_message("Connexion au flux…", theme.WARN)

    def _stop_preview(self) -> None:
        if self._player is not None:
            self._player.release()
            self._player = None
        self._surface.set_live(False)
        self._btn_test.setText("  Tester le flux")
        self._btn_test.setIcon(icons.icon("play", theme.TEXT, 15))
        self._set_preview_message("Test arrêté.", theme.MUTED)

    def _on_preview_status(self, status: str) -> None:
        if status == STATUS_PLAYING:
            self._set_preview_message("Flux reçu : l'image s'affiche.", theme.LIVE)
        elif status == STATUS_CONNECTING:
            self._set_preview_message("Connexion au flux…", theme.WARN)
        elif status == STATUS_ERROR:
            self._set_preview_message(_error_advice(self.current_camera()), theme.ERROR)

    def _set_preview_message(self, message: str, color: str) -> None:
        self._preview_status.setText(message)
        self._preview_status.setStyleSheet(f"color: {color}; font-size: 8.5pt;")

    def _save(self) -> None:
        camera = self.current_camera()
        problems = rtsp.validate(camera)
        if problems:
            QMessageBox.warning(self, "Caméra incomplète", "\n".join(problems))
            return
        self._stop_preview()
        self._result_camera = camera
        self.accept()

    def result_camera(self) -> Camera | None:
        return getattr(self, "_result_camera", None)

    # ----- événements -----------------------------------------------------
    def done(self, result: int) -> None:  # noqa: N802 - API Qt
        self._stop_preview()
        super().done(result)


def _error_advice(camera: Camera) -> str:
    tips = [
        "Flux injoignable.",
        "Vérifie l'adresse IP, le port et que la caméra est allumée.",
        "Vérifie identifiant / mot de passe (compte créé sur la caméra).",
        "Le RTSP doit être activé dans les réglages de la caméra.",
    ]
    if brands.get(camera.brand).is_custom:
        tips.append("L'URL personnalisée peut contenir une erreur de chemin.")
    return " ".join(tips)
