"""Point d'entrée : initialisation du journal, de Qt, de libVLC et de la fenêtre principale."""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_NAME, APP_VERSION, ORG_NAME, paths
from .config import Store
from .ui import icons, theme
from .ui.main_window import MainWindow
from .vlc_backend import VlcEngine

log = logging.getLogger(__name__)


def _config_override() -> Path | None:
    """Permet un fichier de configuration alternatif (tests, profil « portable »)."""
    override = os.environ.get("VIGIECAM_CONFIG")
    return Path(override) if override else None


def _install_excepthook() -> None:
    """Consigne toute erreur non gérée dans le journal (indispensable en mode fenêtré)."""

    def hook(exc_type, exc_value, traceback) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, traceback)
            return
        log.critical("Erreur non gérée", exc_info=(exc_type, exc_value, traceback))

    sys.excepthook = hook


def _set_app_user_model_id() -> None:
    """Regroupe la fenêtre sous son icône dans la barre des tâches Windows."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VigieCam.CameraViewer")
    except Exception:  # pragma: no cover - dépend de l'OS
        pass


def _setup_logging() -> None:
    handlers: list[logging.Handler] = []
    try:
        handlers.append(
            logging.handlers.RotatingFileHandler(
                paths.log_path(), maxBytes=1_000_000, backupCount=3, encoding="utf-8"
            )
        )
    except OSError:
        pass
    if not getattr(sys, "frozen", False):
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s : %(message)s",
        handlers=handlers or [logging.NullHandler()],
    )


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv if argv is None else argv)
    _setup_logging()
    _install_excepthook()
    log.info("Démarrage de %s %s", APP_NAME, APP_VERSION)

    _set_app_user_model_id()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(arguments)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORG_NAME)
    app.setWindowIcon(icons.app_icon())
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet(theme.stylesheet())

    store = Store.load(_config_override())
    engine = VlcEngine(store.settings)
    if not engine.available:
        QMessageBox.critical(
            None,
            "Moteur vidéo introuvable",
            f"{engine.error}\n\n"
            "Deux solutions :\n"
            "  •  installer VLC depuis videolan.org (version 64 bits) ;\n"
            "  •  ou replacer le dossier « vlc » livré avec VigieCam à côté de l'exécutable.",
        )
        return 2

    window = MainWindow(store, engine)
    minimized = "--minimized" in arguments or store.settings.start_minimized
    log.info(
        "Configuration chargée : %s caméra(s), disposition %s, moteur %s",
        len(store.cameras),
        store.settings.layout,
        store.settings.vout,
    )
    if minimized:
        window.hide_to_tray()
        log.info("Démarrage minimisé dans la zone de notification")
    else:
        window.show()
        log.info("Fenêtre affichée : visible=%s", window.isVisible())
        if not store.cameras:
            QTimer.singleShot(350, window.add_camera)

    exit_code = app.exec()
    log.info("Fermeture de %s (code %s)", APP_NAME, exit_code)
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
