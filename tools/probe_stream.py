"""Outil de développement : vérifie le décodage d'un flux et enregistre une image.

    python tools/probe_stream.py rtsp://127.0.0.1:8554/cam1 --transport udp --out build/probe.png
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from vigiecam.models import Camera, Settings  # noqa: E402
from vigiecam.vlc_backend import STATUS_PLAYING, CameraPlayer, VlcEngine  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--transport", default="udp", choices=("udp", "tcp"))
    parser.add_argument("--out", default="build/probe.png")
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--latency", default="balanced")
    args = parser.parse_args()

    app = QApplication(sys.argv[:1])
    settings = Settings(latency=args.latency)
    engine = VlcEngine(settings)
    if not engine.available:
        print(f"ECHEC libVLC : {engine.error}")
        return 2

    camera = Camera(name="Sonde", brand="custom", custom_url=args.url, transport=args.transport,
                    port=554)
    camera.custom_url = args.url

    surface = QWidget()
    surface.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
    surface.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
    surface.resize(640, 360)
    surface.move(60, 60)
    surface.show()

    player = CameraPlayer(engine)
    player.attach(int(surface.winId()))
    started = time.monotonic()
    player.start(camera, settings)

    state = {"snapshot_done": False, "playing_at": None}

    def check() -> None:
        status = player.status
        elapsed = time.monotonic() - started
        if status == STATUS_PLAYING and state["playing_at"] is None:
            state["playing_at"] = elapsed
            print(f"LECTURE en {elapsed:.2f} s")
        if status == STATUS_PLAYING and not state["snapshot_done"] and elapsed > (state["playing_at"] or 0) + 1.5:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            ok = player.snapshot(out)
            size = out.stat().st_size if out.exists() else 0
            print(f"CAPTURE {'OK' if ok else 'ECHEC'} -> {out} ({size} octets)")
            state["snapshot_done"] = True
            player.release()
            surface.close()
            app.quit()
        if elapsed > args.timeout:
            print(f"DELAI DEPASSE (statut final : {status})")
            player.release()
            surface.close()
            app.quit()

    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(200)
    app.exec()
    return 0 if state["snapshot_done"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
