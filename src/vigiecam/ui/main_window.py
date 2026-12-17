"""Fenêtre principale : en-tête d'actions, mosaïque, pied de page et icône de notification."""

from __future__ import annotations

import logging

from PySide6.QtCore import QByteArray, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION
from ..config import Store
from .. import layouts
from ..models import Settings
from ..vlc_backend import VlcEngine
from . import icons, theme
from .camera_dialog import CameraDialog
from .cameras_dialog import CamerasDialog
from .grid_view import GridView
from .settings_dialog import SettingsDialog
from .widgets import divider, icon_button, set_button_icon

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Vue mosaïque des caméras : pagination, mode solo, zone de notification."""

    def __init__(self, store: Store, engine: VlcEngine) -> None:
        super().__init__()
        self._store = store
        self._engine = engine
        self._settings: Settings = store.settings
        self._solo: tuple[str, int, bool] | None = None
        self._tray_notice_shown = False
        self._fallback_stage = 0
        self._layout_actions: dict[str, QAction] = {}

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(icons.app_icon())
        self.setMinimumSize(QSize(720, 460))

        self._status_timer = QTimer(self)
        self._status_timer.setInterval(1000)
        self._status_timer.timeout.connect(self._update_footer)

        self._rotate_timer = QTimer(self)
        self._rotate_timer.timeout.connect(self._rotate_tick)

        self._message_timer = QTimer(self)
        self._message_timer.setSingleShot(True)
        self._message_timer.setInterval(6000)
        self._message_timer.timeout.connect(self._clear_message)

        self._build_ui()
        self._build_tray()
        self._build_shortcuts()
        self._restore_geometry()
        self._apply_settings()
        self._refresh_cameras()
        self._status_timer.start()
        self._fallback_timer = QTimer(self)
        self._fallback_timer.setSingleShot(True)
        self._fallback_timer.timeout.connect(self._check_display_fallback)
        self._fallback_timer.start(12000)

    # ------------------------------------------------------------------
    # Construction de l'interface
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        self._body = QVBoxLayout()
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(0)
        self._grid = GridView(self._engine, self._settings, self)
        self._connect_grid(self._grid)
        self._body.addWidget(self._grid)
        root.addLayout(self._body, 1)

        root.addWidget(self._build_footer())
        self.setCentralWidget(central)

    def _build_header(self) -> QWidget:
        header = QWidget(self)
        header.setObjectName("Header")
        header.setFixedHeight(54)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(14, 0, 12, 0)
        layout.setSpacing(9)

        logo = QLabel(header)
        logo.setPixmap(icons.app_icon().pixmap(24, 24))
        logo.setFixedSize(26, 26)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(0)
        brand = QLabel(APP_NAME, header)
        brand.setObjectName("Brand")
        self._subtitle = QLabel("", header)
        self._subtitle.setObjectName("BrandSub")
        titles.addWidget(brand)
        titles.addWidget(self._subtitle)

        self._btn_add = QPushButton("  Caméra", header)
        self._btn_add.setIcon(icons.icon("plus", "#ffffff", 15))
        self._btn_add.setProperty("variant", "primary")
        self._btn_add.setToolTip("Ajouter une caméra (Ctrl+N)")
        self._btn_add.clicked.connect(self.add_camera)

        self._btn_manage = QPushButton("  Caméras", header)
        self._btn_manage.setIcon(icons.icon("cameras", theme.TEXT, 15))
        self._btn_manage.setToolTip("Gérer la liste des caméras (Ctrl+E)")
        self._btn_manage.clicked.connect(self.manage_cameras)

        self._btn_layout = QToolButton(header)
        self._btn_layout.setIcon(icons.icon("grid", theme.TEXT, 17))
        self._btn_layout.setIconSize(QSize(17, 17))
        self._btn_layout.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._btn_layout.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._btn_layout.setToolTip("Disposition de la mosaïque")
        self._btn_layout.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_layout.setMenu(self._build_layout_menu())

        self._btn_prev = icon_button("chevron-left", "Page précédente (Page préc.)")
        self._page_label = QLabel("1 / 1", header)
        self._page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._page_label.setMinimumWidth(46)
        self._btn_next = icon_button("chevron-right", "Page suivante (Page suiv.)")
        self._btn_prev.clicked.connect(self._previous_page)
        self._btn_next.clicked.connect(self._next_page)

        self._btn_rotate = icon_button("play", "Rotation automatique des pages", checkable=True)
        self._btn_rotate.toggled.connect(self._toggle_rotation)

        self._btn_mute = icon_button("mic", "Couper le son de toutes les caméras", checkable=True)
        self._btn_mute.toggled.connect(self._toggle_mute_all)

        self._btn_settings = icon_button("sliders", "Réglages (Ctrl+,)")
        self._btn_settings.clicked.connect(self.open_settings)

        self._btn_pin = icon_button("pin", "Toujours au premier plan", checkable=True)
        self._btn_pin.toggled.connect(self._toggle_always_on_top)

        self._btn_full = icon_button("expand", "Plein écran (F11)", checkable=True)
        self._btn_full.clicked.connect(self._toggle_fullscreen)

        layout.addWidget(logo)
        layout.addLayout(titles)
        layout.addSpacing(6)
        layout.addWidget(divider())
        layout.addWidget(self._btn_add)
        layout.addWidget(self._btn_manage)
        layout.addWidget(divider())
        layout.addWidget(self._btn_layout)
        layout.addSpacing(2)
        layout.addWidget(self._btn_prev)
        layout.addWidget(self._page_label)
        layout.addWidget(self._btn_next)
        layout.addWidget(self._btn_rotate)
        layout.addStretch(1)
        layout.addWidget(self._btn_mute)
        layout.addWidget(self._btn_settings)
        layout.addWidget(self._btn_pin)
        layout.addWidget(self._btn_full)
        return header

    def _build_layout_menu(self) -> QMenu:
        menu = QMenu(self)
        group = QActionGroup(self)
        group.setExclusive(True)

        def add(keys: tuple[str, ...]) -> None:
            for key in keys:
                arrangement = layouts.get(key)
                action = QAction(f"{arrangement.label}   —   {arrangement.cameras}", self, checkable=True)
                action.triggered.connect(lambda _checked=False, k=arrangement.key: self._set_layout(k))
                group.addAction(action)
                menu.addAction(action)
                self._layout_actions[arrangement.key] = action

        menu.addSection("Mosaïques égales")
        add(layouts.GRID_KEYS)
        menu.addSection("Une grande vue")
        add(layouts.FOCUS_KEYS)
        menu.addSeparator()

        equal = QAction("Tailles égales (cette disposition)", self)
        equal.triggered.connect(self._reset_sizes)
        menu.addAction(equal)

        hint = QAction("Astuce : fais glisser les traits entre les vignettes.", self)
        hint.setEnabled(False)
        menu.addAction(hint)
        return menu

    def _build_footer(self) -> QWidget:
        footer = QWidget(self)
        footer.setObjectName("Footer")
        footer.setFixedHeight(28)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(10)

        self._footer_status = QLabel("", footer)
        self._footer_status.setObjectName("FooterText")
        self._footer_message = QLabel("", footer)
        self._footer_message.setObjectName("FooterText")
        self._footer_message.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        version = QLabel(f"v{APP_VERSION}", footer)
        version.setObjectName("FooterText")

        layout.addWidget(self._footer_status)
        layout.addStretch(1)
        layout.addWidget(self._footer_message)
        layout.addWidget(divider())
        layout.addWidget(version)
        return footer

    def _build_tray(self) -> None:
        self._tray = QSystemTrayIcon(icons.app_icon(), self)
        self._tray.setToolTip(APP_NAME)
        menu = QMenu()
        action_open = QAction("Ouvrir VigieCam", menu)
        action_open.triggered.connect(self._restore_from_tray)
        action_next = QAction("Page suivante", menu)
        action_next.triggered.connect(self._next_page)
        action_quit = QAction("Quitter", menu)
        action_quit.triggered.connect(self._quit)
        menu.addAction(action_open)
        menu.addAction(action_next)
        menu.addSeparator()
        menu.addAction(action_quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray_menu = menu
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    def _build_shortcuts(self) -> None:
        bindings = (
            ("Ctrl+N", self.add_camera),
            ("Ctrl+E", self.manage_cameras),
            ("Ctrl+,", self.open_settings),
            ("F11", self._toggle_fullscreen),
            ("Esc", self.exit_solo),
            ("Ctrl+R", self._reload_streams),
            ("Ctrl+Shift+M", self._toggle_mute_all_shortcut),
            ("PageDown", self._next_page),
            ("PageUp", self._previous_page),
        )
        for sequence, slot in bindings:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(slot)

        for index, key in enumerate(layouts.GRID_KEYS, start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index}"), self)
            shortcut.activated.connect(lambda k=key: self._set_layout(k))

    def _connect_grid(self, grid: GridView) -> None:
        grid.fullscreen_requested.connect(self.enter_solo)
        grid.edit_requested.connect(self.edit_camera)
        grid.notify.connect(self._notify)
        grid.sizes_changed.connect(self._remember_sizes)

    # ------------------------------------------------------------------
    # Réglages et état
    # ------------------------------------------------------------------
    def _restore_geometry(self) -> None:
        raw = self._settings.window_geometry
        if raw:
            try:
                self.restoreGeometry(QByteArray.fromBase64(raw.encode("ascii")))
                return
            except Exception:
                log.warning("Géométrie de fenêtre illisible, taille par défaut appliquée")
        self.resize(1180, 700)

    def _apply_settings(self) -> None:
        self._apply_layout()
        self._apply_always_on_top(self._settings.always_on_top)
        self._apply_rotation()
        self._apply_mute_all()
        self._update_controls()
        self._update_footer()

    def _apply_layout(self) -> None:
        if self._solo is not None:
            return
        arrangement = layouts.get(self._settings.layout)
        self._settings.layout = arrangement.key
        self._grid.set_arrangement(arrangement.key)
        self._sync_layout_button(arrangement)
        self._refresh_menu_state()

    def _apply_always_on_top(self, enabled: bool) -> None:
        # setWindowFlag est l'API sûre : les opérations bit à bit sur les énumérations
        # PySide6 peuvent produire des drapeaux invalides (fenêtre transformée en popup).
        if bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) == bool(enabled):
            return
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if visible:
            self.show()
        self._btn_pin.blockSignals(True)
        self._btn_pin.setChecked(enabled)
        self._btn_pin.blockSignals(False)

    def _apply_rotation(self) -> None:
        if self._settings.rotate_pages:
            self._rotate_timer.start(max(5, self._settings.rotate_seconds) * 1000)
        else:
            self._rotate_timer.stop()
        self._btn_rotate.blockSignals(True)
        self._btn_rotate.setChecked(self._settings.rotate_pages)
        self._btn_rotate.blockSignals(False)
        set_button_icon(self._btn_rotate, "pause" if self._settings.rotate_pages else "play")

    def _apply_mute_all(self) -> None:
        self._grid.set_muted_all(self._settings.mute_all)
        self._btn_mute.blockSignals(True)
        self._btn_mute.setChecked(self._settings.mute_all)
        self._btn_mute.blockSignals(False)
        set_button_icon(self._btn_mute, "mic-off" if self._settings.mute_all else "mic")

    def _refresh_cameras(self, goto: str | None = None) -> None:
        cameras = self._store.visible_cameras()
        self._grid.set_cameras(cameras)
        self._apply_layout() if self._solo is None else None
        if goto:
            self._goto_camera(goto)
        self._subtitle.setText(f"{len(cameras)} caméra(s) configurée(s)" if cameras else "Aucune caméra")
        self.setWindowTitle(f"{APP_NAME} — {len(cameras)} caméra(s)" if cameras else APP_NAME)
        self._update_controls()
        self._update_footer()

    def _goto_camera(self, camera_id: str) -> None:
        page = self._grid.page_of_camera(camera_id)
        if page is not None:
            self._grid.set_page(page)

    def _update_controls(self) -> None:
        if self._solo is not None:
            self._page_label.setText("Solo")
        else:
            self._page_label.setText(f"{self._grid.page + 1} / {self._grid.page_count()}")
        multiple = self._grid.page_count() > 1
        self._btn_prev.setEnabled(multiple)
        self._btn_next.setEnabled(multiple)
        self._btn_layout.setText(
            "Solo" if self._solo is not None else layouts.get(self._settings.layout).short
        )
        self._btn_full.blockSignals(True)
        self._btn_full.setChecked(self.isFullScreen())
        self._btn_full.blockSignals(False)

    def _update_footer(self) -> None:
        playing, connecting, failing = self._grid.statuses()
        total = len(self._store.visible_cameras())
        parts = [f"{total} caméra(s)"]
        parts.append(f"{playing} en direct")
        if connecting:
            parts.append(f"{connecting} en connexion")
        if failing:
            parts.append(f"{failing} hors ligne")
        text = "   ·   ".join(parts)
        if self._solo is not None:
            text += "   ·   mode solo (Échap pour sortir)"
        self._footer_status.setText(text)
        if self._tray.isVisible():
            self._tray.setToolTip(f"{APP_NAME} — {parts[0]}, {parts[1]}")

    def _notify(self, message: str) -> None:
        self._footer_message.setText(message)
        self._message_timer.start()

    def _clear_message(self) -> None:
        self._footer_message.setText("")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def add_camera(self) -> None:
        dialog = CameraDialog(self._engine, self._settings, None, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            camera = dialog.result_camera()
            if camera is None:
                return
            self._store.add(camera)
            self._store.save()
            self._refresh_cameras(goto=camera.id)
            self._notify(f"Caméra « {camera.display_name()} » ajoutée.")

    def edit_camera(self, camera_id: str) -> None:
        camera = self._store.get(camera_id)
        if camera is None:
            return
        dialog = CameraDialog(self._engine, self._settings, camera, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated = dialog.result_camera()
            if updated is None:
                return
            self._store.update(updated)
            self._store.save()
            self._refresh_cameras(goto=updated.id)
            self._notify("Caméra mise à jour.")

    def manage_cameras(self) -> None:
        dialog = CamerasDialog(self._store, self._engine, self._settings, self)
        dialog.exec()
        if dialog.changed:
            self._settings = self._store.settings
            self._refresh_cameras()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self._settings, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        updated = dialog.result_settings()
        engine_changed = (
            updated.hardware_decode != self._settings.hardware_decode
            or updated.vout != self._settings.vout
        )
        latency_changed = updated.latency != self._settings.latency
        self._settings = updated
        self._store.settings = updated
        self._store.save()

        if engine_changed:
            self._rebuild_engine()
        else:
            self._grid.refresh_settings(updated)
            self._apply_settings()
            if latency_changed:
                self._grid.reload()
        self._notify("Réglages enregistrés.")

    FALLBACK_ENGINES = ("directdraw", "wingdi")

    def _check_display_fallback(self) -> None:
        """Si des flux « jouent » sans afficher d'image, essaie un autre moteur d'affichage."""
        if self._settings.vout != "auto":
            return
        if self._grid.playing_count() == 0 or self._grid.has_any_vout():
            return
        if self._fallback_stage >= len(self.FALLBACK_ENGINES):
            return
        candidate = self.FALLBACK_ENGINES[self._fallback_stage]
        self._fallback_stage += 1
        log.warning("Aucune sortie vidéo détectée : bascule automatique sur %s", candidate)
        self._settings.vout = candidate
        self._store.settings = self._settings
        self._rebuild_engine()
        self._notify(
            f"Écran noir détecté : bascule sur le moteur « {candidate} ». "
            "Réglages → Moteur d'affichage pour en choisir un autre."
        )
        if self._fallback_stage < len(self.FALLBACK_ENGINES):
            self._fallback_timer.start(12000)

    def _rebuild_engine(self) -> None:
        """Recrée l'instance libVLC (nécessaire au changement de décodage matériel)."""
        self._grid.shutdown()
        self._body.removeWidget(self._grid)
        self._grid.deleteLater()

        engine = VlcEngine(self._settings, self)
        if not engine.available:
            log.error("Nouvelle instance libVLC indisponible : %s", engine.error)
        self._engine = engine

        self._grid = GridView(self._engine, self._settings, self)
        self._connect_grid(self._grid)
        self._body.addWidget(self._grid)
        self._apply_layout()
        self._refresh_cameras()
        self._apply_mute_all()

    def _set_layout(self, key: str) -> None:
        arrangement = layouts.get(key)
        self._solo = None
        self._settings.layout = arrangement.key
        self._store.save()
        self._grid.set_arrangement(arrangement.key)
        self._sync_layout_button(arrangement)
        self._refresh_menu_state()
        self._adopt_current_page()
        self._update_controls()
        self._update_footer()

    def _sync_layout_button(self, arrangement: layouts.Arrangement | None = None) -> None:
        current = arrangement or layouts.get(self._settings.layout)
        self._btn_layout.setText(current.short)
        self._btn_layout.setToolTip(
            f"Disposition : {current.label} ({current.cameras})\n"
            "Fais glisser les traits entre les vignettes pour ajuster les tailles."
        )

    def _refresh_menu_state(self) -> None:
        action = self._layout_actions.get(self._settings.layout)
        if action is not None:
            action.setChecked(True)

    def _remember_sizes(self) -> None:
        """Mémorise la position des traits de la disposition affichée."""
        if self._solo is not None:
            return
        states = self._grid.splitter_states()
        if not states:
            return
        self._settings.mosaic_state[self._settings.layout] = states
        self._store.save()

    def _reset_sizes(self) -> None:
        self._grid.reset_sizes()
        self._remember_sizes()
        self._notify("Tailles des vignettes réinitialisées.")

    def _adopt_current_page(self) -> None:
        self._settings.last_page = self._grid.page

    def _next_page(self) -> None:
        if self._solo is not None:
            self.exit_solo()
        self._grid.next_page()
        self._adopt_current_page()
        self._update_controls()
        self._update_footer()

    def _previous_page(self) -> None:
        if self._solo is not None:
            self.exit_solo()
        self._grid.previous_page()
        self._adopt_current_page()
        self._update_controls()
        self._update_footer()

    def _rotate_tick(self) -> None:
        if self._grid.page_count() > 1:
            self._grid.next_page()
            self._adopt_current_page()
            self._update_controls()
            self._update_footer()

    def _toggle_rotation(self, enabled: bool) -> None:
        self._settings.rotate_pages = enabled
        self._store.save()
        self._apply_rotation()
        self._notify(
            f"Rotation automatique activée (toutes les {self._settings.rotate_seconds} s)."
            if enabled
            else "Rotation automatique désactivée."
        )

    def _toggle_mute_all(self, muted: bool) -> None:
        self._settings.mute_all = muted
        self._store.save()
        self._apply_mute_all()
        self._notify("Son coupé sur toutes les caméras." if muted else "Son réactivé.")

    def _toggle_mute_all_shortcut(self) -> None:
        self._btn_mute.setChecked(not self._btn_mute.isChecked())

    def _toggle_always_on_top(self, enabled: bool) -> None:
        self._settings.always_on_top = enabled
        self._store.save()
        self._apply_always_on_top(enabled)
        self._notify("Fenêtre au premier plan." if enabled else "Fenêtre normale.")

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            if self._solo is not None:
                self.exit_solo()
            else:
                self.showNormal()
        else:
            self.showFullScreen()
        self._update_controls()

    def _reload_streams(self) -> None:
        self._grid.reload()
        self._notify("Flux relancés.")

    # ------------------------------------------------------------------
    # Mode solo / disposition
    # ------------------------------------------------------------------
    def enter_solo(self, camera_id: str) -> None:
        cameras = self._store.visible_cameras()
        index = next((position for position, camera in enumerate(cameras) if camera.id == camera_id), None)
        if index is None:
            return
        if self._solo is None:
            self._solo = (self._settings.layout, self._grid.page, self.isFullScreen())
        self._grid.set_arrangement(layouts.SOLO_KEY)
        self._grid.set_page(index)
        if not self.isFullScreen():
            self.showFullScreen()
        self._update_controls()
        self._update_footer()

    def exit_solo(self) -> None:
        if self._solo is None:
            if self.isFullScreen():
                self.showNormal()
                self._update_controls()
            return
        key, page, was_fullscreen = self._solo
        self._solo = None
        self._grid.set_arrangement(key)
        self._grid.set_page(page)
        if not was_fullscreen and self.isFullScreen():
            self.showNormal()
        self._update_controls()
        self._update_footer()

    # ------------------------------------------------------------------
    # Zone de notification et fermeture
    # ------------------------------------------------------------------
    def showEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().showEvent(event)
        log.info("Fenêtre affichée (%s caméra(s) visibles)", len(self._store.visible_cameras()))
        QTimer.singleShot(0, self._grid.start_visible)

    def hideEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().hideEvent(event)
        log.info("Fenêtre masquée")

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self._tray_notice_shown = False
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def hide_to_tray(self) -> None:
        self.hide()
        if self._tray.isVisible() and not self._tray_notice_shown:
            self._tray.showMessage(
                APP_NAME,
                "VigieCam continue de tourner en arrière-plan.",
                icons.app_icon(),
                3000,
            )
            self._tray_notice_shown = True

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - API Qt
        self._store.settings.window_geometry = bytes(self.saveGeometry().toBase64()).decode("ascii")
        self._store.settings.last_page = self._grid.page
        self._store.settings = self._settings
        self._store.save()

        if self._settings.close_to_tray and self._tray.isVisible():
            event.ignore()
            self.hide_to_tray()
            return
        self._shutdown()
        event.accept()

    def _shutdown(self) -> None:
        self._status_timer.stop()
        self._rotate_timer.stop()
        self._fallback_timer.stop()
        try:
            self._grid.shutdown()
        except Exception:
            log.exception("Arrêt des lecteurs impossible")
        self._tray.hide()

    def _quit(self) -> None:
        self._shutdown()
        QApplication.instance().quit()
