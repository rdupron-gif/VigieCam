"""Démarrage automatique avec Windows (clé de registre HKCU\\...\\Run)."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "VigieCam"


def is_supported() -> bool:
    return sys.platform == "win32"


def command_line() -> str:
    """Ligne de commande à enregistrer pour lancer l'application minimisée."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable)
        return f'"{exe}" --minimized'
    entry = Path(__file__).resolve().parents[2] / "vigiecam.py"
    return f'"{Path(sys.executable)}" "{entry}" --minimized'


def is_enabled() -> bool:
    if not is_supported():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _type = winreg.QueryValueEx(key, VALUE_NAME)
            return bool(value)
    except FileNotFoundError:
        return False
    except OSError as exc:
        log.warning("Lecture du démarrage automatique impossible : %s", exc)
        return False


def set_enabled(enabled: bool) -> bool:
    """Active ou désactive le lancement automatique. Retourne l'état effectif."""
    if not is_supported():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command_line())
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        return is_enabled()
    except OSError as exc:
        log.error("Modification du démarrage automatique impossible : %s", exc)
        return is_enabled()
