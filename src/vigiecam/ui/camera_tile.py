"""Vignette d'une caméra : en-tête avec état et actions, surface vidéo libVLC."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QPainter, QPalette
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import paths, rtsp
from ..models import Camera, Settings
from ..vlc_backend import (
    STATUS_CONNECTING,
    STATUS_ERROR,
    STATUS_OFF,
    STATUS_PLAYING,
    CameraPlayer,
    VlcEngine,
)
from . import icons, theme
from .widgets import ElidedLabel, StatusDot, icon_button, set_button_icon

_SAFE_NAME = re.compile(r"[^\w\-. ]+", re.UNICODE)


class VideoSurface(QWidget):
    """Fenêtre native dans laquelle libVLC dessine directement (décodage matériel)."""

    double_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor("#05070b"))
        self.setPalette(palette)
        self._live = False

    def set_live(self, live: bool) -> None:
        self._live = live
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        # Quand libVLC occupe la fenêtre, on ne peint rien : aucun clignotement.
        if self._live:
            return
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#05070b"))
        painter.end()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - API Qt
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)


class CameraTile(QFrame):
    """Une case de la mosaïque, liée à une caméra (ou vide)."""

    fullscreen_requested = Signal(str)
    edit_requested = Signal(str)
    notify = Signal(str)

    HEADER_HEIGHT = 30

    def __init__(self, engine: VlcEngine, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._settings = settings
        self._camera: Camera | None = None
        self._active = False
        self._last_status = STATUS_OFF

        self.setObjectName("CameraTile")
        self.setMinimumSize(QSize(220, 150))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(
            f"QFrame#CameraTile {{ background: {theme.CARD}; border: 1px solid {theme.BORDER};"
            f" border-radius: 10px; }}"
        )

        self.player = CameraPlayer(engine)
        self.player.status_changed.connect(self._on_status)
        self.player.set_muted(True)

        self._build_ui()

    # ----- construction ---------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._header = QWidget(self)
        self._header.setFixedHeight(self.HEADER_HEIGHT)
        self._header.setStyleSheet(
            f"background: {theme.CARD_ALT}; border-top-left-radius: 9px;"
            f" border-top-right-radius: 9px; border-bottom: 1px solid {theme.BORDER};"
        )
        header_layout = QHBoxLayout(self._header)
        header_layout.setContentsMargins(9, 0, 5, 0)
        header_layout.setSpacing(7)

        self._dot = StatusDot(9, self._header)
        self._name = ElidedLabel("Emplacement libre", self._header)
        name_font = self._name.font()
        name_font.setWeight(name_font.Weight.DemiBold)
        self._name.setFont(name_font)

        self._btn_mute = icon_button("mic-off", "Couper / rétablir le son", size=15, object_name="TileButton")
        self._btn_mute.setCheckable(True)
        self._btn_mute.setChecked(True)
        self._btn_mute.clicked.connect(self._toggle_mute)

        self._btn_snap = icon_button("snapshot", "Capture d'écran (PNG)", size=15, object_name="TileButton")
        self._btn_snap.clicked.connect(self.take_snapshot)

        self._btn_full = icon_button(
            "expand", "Plein écran (double-clic sur la vignette)", size=15, object_name="TileButton"
        )
        self._btn_full.clicked.connect(self._emit_fullscreen)

        header_layout.addWidget(self._dot)
        header_layout.addWidget(self._name, 1)
        for button in (self._btn_mute, self._btn_snap, self._btn_full):
            button.setFixedSize(22, 22)
            header_layout.addWidget(button)

        self._stack = QStackedWidget(self)
        self._surface = VideoSurface(self._stack)
        self._surface.double_clicked.connect(self._emit_fullscreen)
        self._status_page = self._build_status_page()
        self._stack.addWidget(self._status_page)
        self._stack.addWidget(self._surface)

        root.addWidget(self._header)
        root.addWidget(self._stack, 1)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    def _build_status_page(self) -> QWidget:
        page = QWidget(self._stack)
        page.setStyleSheet(
            "background: #05070b; border-bottom-left-radius: 9px; border-bottom-right-radius: 9px;"
        )
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 10, 14, 14)
        layout.setSpacing(6)
        layout.addStretch(1)

        self._status_icon = QLabel(page)
        self._status_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_icon.setPixmap(icons.pixmap("cameras", theme.MUTED, 30))

        self._status_title = QLabel("Emplacement libre", page)
        self._status_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_font = self._status_title.font()
        title_font.setWeight(title_font.Weight.DemiBold)
        self._status_title.setFont(title_font)

        self._status_hint = QLabel("Ajoute une caméra via le bouton « + Caméra ».", page)
        self._status_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_hint.setWordWrap(True)
        self._status_hint.setStyleSheet(f"color: {theme.MUTED}; font-size: 8.5pt;")

        layout.addWidget(self._status_icon)
        layout.addWidget(self._status_title)
        layout.addWidget(self._status_hint)
        layout.addStretch(1)
        return page

    # ----- cycle de vie ---------------------------------------------------
    @property
    def camera(self) -> Camera | None:
        return self._camera

    @property
    def status(self) -> str:
        return self._last_status

    def set_camera(self, camera: Camera | None, settings: Settings | None = None) -> None:
        """Attache (ou détache) la caméra affichée sans relancer un flux déjà actif."""
        if settings is not None:
            self._settings = settings
        previous_id = self._camera.id if self._camera else None
        self._camera = camera

        if camera is None:
            self._name.setText("Emplacement libre")
            self.setToolTip("")
            self.player.stop()
            self._last_status = STATUS_OFF
            self._dot.set_status(STATUS_OFF)
            self._surface.set_live(False)
            self._show_status("Emplacement libre", "Ajoute une caméra via le bouton « + Caméra ».", "cameras")
            for button in (self._btn_mute, self._btn_snap, self._btn_full):
                button.setEnabled(False)
            return

        for button in (self._btn_mute, self._btn_snap, self._btn_full):
            button.setEnabled(True)
        self._name.setText(camera.display_name())
        self.setToolTip(
            f"{camera.display_name()} — {camera.brand_label}\n"
            f"{rtsp.mask_credentials(camera.url())}\n"
            f"{'Flux principal' if camera.stream == 'main' else 'Sous-flux'} · RTSP {camera.transport.upper()}"
        )

        if camera.id == previous_id and self._active and self.player.status in (STATUS_PLAYING, STATUS_CONNECTING):
            return
        if self._active:
            self._start_if_ready()
        else:
            self._show_status("En pause", "Cette vignette n'est pas sur la page affichée.", "pause")

    def set_active(self, active: bool) -> None:
        """Active la lecture (page affichée) ou la suspend pour économiser réseau et CPU."""
        if active == self._active:
            return
        self._active = active
        if not active:
            self.player.stop()
            self._last_status = STATUS_OFF
            self._dot.set_status(STATUS_OFF)
            return
        if self._camera is not None:
            self._start_if_ready()

    def _start_if_ready(self) -> None:
        """Lance le flux seulement si la vignette a une vraie fenêtre à l'écran."""
        if self._camera is None or not self._active:
            return
        if not self.isVisible():
            return
        # La surface peut être masquée par le QStackedWidget (page d'état) : sa fenêtre
        # native existe malgré tout dès qu'on la demande.
        hwnd = int(self._surface.winId())
        if not hwnd:
            return
        # Vignette simplement déplacée (changement de disposition) : la surface
        # native et le flux sont les mêmes, on ne relance rien.
        if self.player.is_streaming(self._camera, hwnd):
            return
        self.player.attach(hwnd)
        self.player.start(self._camera, self._settings)

    def refresh_settings(self, settings: Settings) -> None:
        self._settings = settings

    def shutdown(self) -> None:
        self.player.release()

    # ----- affichage de l'état -------------------------------------------
    def _show_status(self, title: str, hint: str, icon_name: str, color: str = theme.MUTED) -> None:
        self._status_title.setText(title)
        self._status_hint.setText(hint)
        self._status_icon.setPixmap(icons.pixmap(icon_name, color, 30))
        self._surface.set_live(False)
        self._stack.setCurrentWidget(self._status_page)

    def _on_status(self, status: str) -> None:
        self._last_status = status
        self._dot.set_status(status)
        if status == STATUS_PLAYING:
            self._attach_surface()
            self._stack.setCurrentWidget(self._surface)
            self._surface.set_live(True)
        elif status == STATUS_CONNECTING:
            self._show_status("Connexion…", "Négociation du flux RTSP.", "refresh", theme.WARN)
        elif status == STATUS_ERROR:
            hint = "Vérifie l'adresse, les identifiants, et que le RTSP est activé sur la caméra."
            self._show_status("Hors ligne", hint, "warning", theme.ERROR)
        elif status == STATUS_OFF:
            self._surface.set_live(False)

    def _attach_surface(self) -> None:
        """Transmet la fenêtre native de la vignette à libVLC."""
        if self._camera is None:
            return
        hwnd = int(self._surface.winId())
        if hwnd:
            self.player.attach(hwnd)

    def showEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().showEvent(event)
        # Les surfaces natives n'existent qu'une fois la vignette affichée.
        QTimer.singleShot(0, self._start_if_ready)

    # ----- actions --------------------------------------------------------
    def _toggle_mute(self) -> None:
        self.set_muted(self._btn_mute.isChecked())

    def set_muted(self, muted: bool) -> None:
        self._btn_mute.setChecked(muted)
        self.player.set_muted(muted)
        set_button_icon(self._btn_mute, "mic-off" if muted else "mic")

    def take_snapshot(self) -> None:
        if self._camera is None:
            return
        if self.player.status != STATUS_PLAYING:
            self.notify.emit("Capture impossible : le flux n'est pas encore actif.")
            return
        directory = Path(self._settings.snapshot_dir) if self._settings.snapshot_dir else paths.default_snapshot_dir()
        slug = _SAFE_NAME.sub("", self._camera.display_name()).strip().replace(" ", "-") or "camera"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = directory / f"{stamp}_{slug}.png"
        if self.player.snapshot(target):
            self.notify.emit(f"Capture enregistrée : {target}")
        else:
            self.notify.emit("La capture a échoué.")

    def _emit_fullscreen(self) -> None:
        if self._camera is not None:
            self.fullscreen_requested.emit(self._camera.id)

    def _show_context_menu(self, position) -> None:
        if self._camera is None:
            return
        menu = QMenu(self)
        action_full = QAction(icons.icon("expand", theme.TEXT, 16), "Plein écran", menu)
        action_full.triggered.connect(self._emit_fullscreen)
        action_snap = QAction(icons.icon("snapshot", theme.TEXT, 16), "Capture d'écran", menu)
        action_snap.setEnabled(self.player.status == STATUS_PLAYING)
        action_snap.triggered.connect(self.take_snapshot)
        action_mute = QAction(icons.icon("mic", theme.TEXT, 16), "Son actif", menu)
        action_mute.setCheckable(True)
        action_mute.setChecked(not self._btn_mute.isChecked())
        action_mute.triggered.connect(lambda checked: self.set_muted(not checked))
        action_reconnect = QAction(icons.icon("refresh", theme.TEXT, 16), "Reconnecter", menu)
        action_reconnect.triggered.connect(self._reconnect)
        action_edit = QAction(icons.icon("edit", theme.TEXT, 16), "Modifier la caméra…", menu)
        action_edit.triggered.connect(lambda: self.edit_requested.emit(self._camera.id))

        menu.addAction(action_full)
        menu.addAction(action_snap)
        menu.addSeparator()
        menu.addAction(action_mute)
        menu.addAction(action_reconnect)
        menu.addSeparator()
        menu.addAction(action_edit)
        menu.exec(self.mapToGlobal(position))

    def _reconnect(self) -> None:
        if self._camera is not None and self._active:
            self._start_if_ready()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - API Qt
        if event.button() == Qt.MouseButton.LeftButton:
            self._emit_fullscreen()
        super().mouseDoubleClickEvent(event)
