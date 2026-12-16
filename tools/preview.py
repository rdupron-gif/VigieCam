"""Outil de développement : rendu hors écran de l'interface en PNG.

    python tools/preview.py --out build/apercu-principal.png --layout "2 × 2" --cameras 5
    python tools/preview.py --out build/apercu-camera.png --dialog camera
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from vigiecam import brands  # noqa: E402
from vigiecam.config import Store  # noqa: E402
from vigiecam.models import Camera, Settings  # noqa: E402
from vigiecam.ui import icons, theme  # noqa: E402
from vigiecam.vlc_backend import VlcEngine  # noqa: E402


def demo_cameras(count: int) -> list[Camera]:
    names = [
        ("Entrée", "hikvision", "192.168.1.64", "main"),
        ("Jardin", "dahua", "192.168.1.65", "sub"),
        ("Garage", "tapo", "192.168.1.66", "main"),
        ("Portail", "reolink", "192.168.1.67", "sub"),
        ("Atelier", "uniview", "192.168.1.68", "main"),
        ("Salon", "axis", "192.168.1.69", "main"),
        ("Cave", "vivotek", "192.168.1.70", "sub"),
        ("Terrasse", "foscam", "192.168.1.71", "main"),
        ("NVR canal 3", "hikvision", "192.168.1.80", "main"),
        ("NVR canal 4", "dahua", "192.168.1.81", "sub"),
    ]
    cameras: list[Camera] = []
    for index in range(count):
        name, brand, host, stream = names[index % len(names)]
        cameras.append(
            Camera(
                name=f"{name}" + (f" {index + 1}" if index >= len(names) else ""),
                brand=brand,
                host=host,
                port=brands.get(brand).default_port,
                username="admin",
                password="MotDePasse!2024",
                channel=1 if index < len(names) else index,
                stream=stream,
            )
        )
    return cameras


def build_app() -> QApplication:
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(theme.stylesheet())
    app.setWindowIcon(icons.app_icon())
    return app


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="build/apercu.png")
    parser.add_argument("--layout", default="2 × 2")
    parser.add_argument("--cameras", type=int, default=4)
    parser.add_argument("--size", default="1280x760")
    parser.add_argument("--dialog", choices=("camera", "settings", "cameras"))
    args = parser.parse_args()

    app = build_app()
    tmpdir = Path(tempfile.mkdtemp(prefix="vigiecam-apercu-"))
    store = Store(path=tmpdir / "config.json")
    store.settings = Settings(layout=args.layout, rotate_pages=True)
    for camera in demo_cameras(args.cameras):
        store.add(camera)

    engine = VlcEngine(store.settings)
    if not engine.available:
        print(f"libVLC indisponible : {engine.error}")
        return 2

    from vigiecam.ui.main_window import MainWindow

    window = MainWindow(store, engine)
    width, height = (int(part) for part in args.size.lower().split("x"))
    window.resize(width, height)

    target = None
    if args.dialog == "camera":
        from vigiecam.ui.camera_dialog import CameraDialog

        target = CameraDialog(engine, store.settings, store.cameras[0], window)
    elif args.dialog == "settings":
        from vigiecam.ui.settings_dialog import SettingsDialog

        target = SettingsDialog(store.settings, window)
    elif args.dialog == "cameras":
        from vigiecam.ui.cameras_dialog import CamerasDialog

        target = CamerasDialog(store, engine, store.settings, window)

    if target is None:
        window.show()
        app.processEvents()
        for _ in range(6):
            app.processEvents()
        pixmap = window.grab()
    else:
        target.show()
        app.processEvents()
        for _ in range(4):
            app.processEvents()
        pixmap = target.grab()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pixmap.save(str(out))
    print(f"Aperçu écrit : {out} ({pixmap.width()}×{pixmap.height()})")
    window._shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
