"""Emplacements de fichiers : données utilisateur, ressources embarquées, journaux."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import APP_NAME


def is_frozen() -> bool:
    """Vrai lorsque l'application tourne depuis l'exécutable PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    """Dossier de l'application : à côté du .exe, ou racine du projet en développement."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def bundle_dir() -> Path:
    """Dossier des ressources embarquées (sys._MEIPASS en mode packagé)."""
    return Path(getattr(sys, "_MEIPASS", app_dir()))


def resource(*parts: str) -> Path:
    """Chemin d'une ressource, en privilégiant la copie embarquée."""
    bundled = bundle_dir().joinpath(*parts)
    if bundled.exists():
        return bundled
    return app_dir().joinpath(*parts)


def user_data_dir() -> Path:
    """%APPDATA%\\VigieCam (créé au besoin)."""
    base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Roaming"
    path = root / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return user_data_dir() / "config.json"


def log_path() -> Path:
    return user_data_dir() / "vigiecam.log"


def default_snapshot_dir() -> Path:
    """Images\\VigieCam par défaut : dossier facile à retrouver depuis l'explorateur."""
    profile = os.environ.get("USERPROFILE")
    home = Path(profile) if profile else Path.home()
    return home / "Pictures" / APP_NAME


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
