"""Vérifie la mosaïque redimensionnable sans écran ni caméra (outil de développement).

    ./.venv/Scripts/python.exe tools/check_mosaic.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from vigiecam import layouts  # noqa: E402
from vigiecam.models import Camera, Settings  # noqa: E402
from vigiecam.ui.grid_view import GridView  # noqa: E402


class StubEngine:
    """Suffit aux vignettes : aucun flux n'est lancé dans ce contrôle."""

    available = False
    instance = None
    error = "stub"

    def permission_report(self) -> dict:  # pragma: no cover - non utilisé ici
        return {}


def cameras(count: int) -> list[Camera]:
    return [
        Camera(name=f"Caméra {index + 1}", host=f"192.168.1.{20 + index}")
        for index in range(count)
    ]


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    app = QApplication.instance() or QApplication([])
    engine = StubEngine()

    for arrangement in layouts.ARRANGEMENTS:
        settings = Settings(layout=arrangement.key)
        view = GridView(engine, settings)
        view.resize(1200, 700)
        view.show()
        app.processEvents()

        check(view.per_page == arrangement.leaves, f"{arrangement.key} : {view.per_page} != {arrangement.leaves}")
        check(len(view._panes) == arrangement.leaves, f"{arrangement.key} : nombre d'emplacements")
        check(
            len(view._splitters) == layouts.count_splitters(arrangement.tree),
            f"{arrangement.key} : nombre de séparateurs",
        )

        view.set_cameras(cameras(7))
        app.processEvents()
        expected_pages = (7 + arrangement.leaves - 1) // arrangement.leaves
        check(view.page_count() == expected_pages, f"{arrangement.key} : pagination")

        for index in range(arrangement.leaves):
            tile = view._tiles[index]
            check(tile.parentWidget() is view._panes[index], f"{arrangement.key} : vignette {index} mal placée")
            check(tile.isVisible(), f"{arrangement.key} : vignette {index} invisible")

        for index in range(arrangement.leaves, len(view._tiles)):
            check(not view._tiles[index].isVisible(), f"{arrangement.key} : vignette {index} devrait être cachée")

        # Un déplacement du trait doit être mémorisé puis restitué tel quel.
        if view._splitters:
            splitter = view._splitters[0]
            sizes = splitter.sizes()
            biggest = max(range(len(sizes)), key=lambda position: sizes[position])
            moved = list(sizes)
            moved[biggest] = max(40, sizes[biggest] // 2)
            splitter.setSizes(moved)
            app.processEvents()
            wanted = splitter.sizes()

            saved = settings
            saved.mosaic_state[arrangement.key] = view.splitter_states()

            again = GridView(engine, saved)
            again.resize(1200, 700)
            again.show()
            app.processEvents()
            got = again._splitters[0].sizes()
            check(
                got == wanted,
                f"{arrangement.key} : tailles non restituées ({got} != {wanted})",
            )
            again.shutdown()
            again.deleteLater()
            app.processEvents()

        check(view.reset_sizes is not None, "reset_sizes")
        view.shutdown()
        view.deleteLater()
        app.processEvents()

    print("Mosaïque : %d dispositions vérifiées." % len(layouts.ARRANGEMENTS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
