"""Génère les icônes PNG de l'application Android depuis l'icône du PC.

    ./.venv/Scripts/python.exe android/make_icons.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QGuiApplication, QIcon

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "build" / "resources" / "vigiecam.ico"
RES = ROOT / "android" / "app" / "src" / "main" / "res"

DENSITIES = {
    "mipmap-mdpi": 48,
    "mipmap-hdpi": 72,
    "mipmap-xhdpi": 96,
    "mipmap-xxhdpi": 144,
    "mipmap-xxxhdpi": 192,
}


def main() -> int:
    if not SOURCE.is_file():
        print(f"Icône introuvable : {SOURCE}", file=sys.stderr)
        return 1
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    icon = QIcon(str(SOURCE))
    for folder, size in DENSITIES.items():
        directory = RES / folder
        directory.mkdir(parents=True, exist_ok=True)
        pixmap = icon.pixmap(QSize(size, size))
        if pixmap.isNull():
            print(f"Échec du rendu en {size}px", file=sys.stderr)
            return 1
        target = directory / "ic_launcher.png"
        pixmap.save(str(target), "PNG")
        # Icône ronde : même image, Android applique le masque.
        pixmap.save(str(directory / "ic_launcher_round.png"), "PNG")
        print(f"{target.relative_to(ROOT)} : {size}x{size}")
    del app
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
