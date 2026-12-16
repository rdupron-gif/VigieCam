"""Mosaïque de vignettes : disposition en grille, pagination, suspension hors page."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QWidget

from ..models import MAX_TILES, Camera, Settings
from ..vlc_backend import STATUS_PLAYING, VlcEngine
from .camera_tile import CameraTile


class GridView(QWidget):
    """Grille fixe de 16 vignettes réutilisées : aucun reparentage, donc pas de surface perdue."""

    fullscreen_requested = Signal(str)
    edit_requested = Signal(str)
    notify = Signal(str)

    def __init__(self, engine: VlcEngine, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._settings = settings
        self._cameras: list[Camera] = []
        self._rows, self._cols = settings.grid
        self._page = 0

        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(10, 10, 10, 10)
        self._grid.setSpacing(8)

        self._tiles: list[CameraTile] = []
        for _index in range(MAX_TILES):
            tile = CameraTile(engine, settings, self)
            tile.fullscreen_requested.connect(self.fullscreen_requested)
            tile.edit_requested.connect(self.edit_requested)
            tile.notify.connect(self.notify)
            tile.hide()
            self._tiles.append(tile)

        self._arrange()

    # ----- API -----------------------------------------------------------
    @property
    def page(self) -> int:
        return self._page

    @property
    def rows(self) -> int:
        return self._rows

    @property
    def cols(self) -> int:
        return self._cols

    @property
    def per_page(self) -> int:
        return max(1, self._rows * self._cols)

    def page_count(self) -> int:
        if not self._cameras:
            return 1
        return max(1, (len(self._cameras) + self.per_page - 1) // self.per_page)

    def set_cameras(self, cameras: list[Camera]) -> None:
        """Liste ordonnée des caméras à afficher (une par vignette, page par page)."""
        self._cameras = list(cameras)
        self._page = min(self._page, self.page_count() - 1)
        self._assign()

    def set_layout(self, rows: int, cols: int) -> None:
        rows = max(1, min(rows, 4))
        cols = max(1, min(cols, 4))
        if (rows, cols) == (self._rows, self._cols):
            return
        self._rows, self._cols = rows, cols
        self._page = min(self._page, self.page_count() - 1)
        self._arrange()
        self._assign()

    def set_page(self, page: int) -> None:
        page = max(0, min(int(page), self.page_count() - 1))
        if page == self._page:
            self._assign()
            return
        self._page = page
        self._assign()

    def next_page(self) -> None:
        self.set_page((self._page + 1) % self.page_count())

    def previous_page(self) -> None:
        self.set_page((self._page - 1) % self.page_count())

    def page_of_camera(self, camera_id: str) -> int | None:
        for index, camera in enumerate(self._cameras):
            if camera.id == camera_id:
                return index // self.per_page
        return None

    def set_muted_all(self, muted: bool) -> None:
        for tile in self._tiles:
            tile.set_muted(muted)

    def refresh_settings(self, settings: Settings) -> None:
        self._settings = settings
        for tile in self._tiles:
            tile.refresh_settings(settings)

    def statuses(self) -> tuple[int, int, int]:
        """(en direct, en connexion, hors ligne) pour la page affichée."""
        playing = connecting = failing = 0
        for tile in self._tiles[: self.per_page]:
            if tile.camera is None:
                continue
            if tile.status == STATUS_PLAYING:
                playing += 1
            elif tile.status == "connecting":
                connecting += 1
            elif tile.status == "error":
                failing += 1
        return playing, connecting, failing

    def playing_count(self) -> int:
        """Nombre de vignettes de la page courante réellement en lecture."""
        return sum(
            1 for tile in self._tiles[: self.per_page]
            if tile.camera is not None and tile.status == STATUS_PLAYING
        )

    def has_any_vout(self) -> bool:
        """Vrai si au moins une vignette affiche réellement une image dans sa surface."""
        return any(
            tile.player.is_embedded()
            for tile in self._tiles[: self.per_page]
            if tile.camera is not None and tile.status == STATUS_PLAYING
        )

    def start_visible(self) -> None:
        """Démarre les flux de la page courante (une fois la fenêtre affichée)."""
        for tile in self._tiles[: self.per_page]:
            tile._start_if_ready()

    def reload(self) -> None:
        """Relance les flux de la page courante (après modification des caméras)."""
        for tile in self._tiles[: self.per_page]:
            camera = tile.camera
            if camera is not None:
                tile.player.start(camera, self._settings)

    def shutdown(self) -> None:
        for tile in self._tiles:
            tile.shutdown()

    # ----- interne -------------------------------------------------------
    def _arrange(self) -> None:
        while self._grid.count():
            self._grid.takeAt(0)

        visible = self.per_page
        for index, tile in enumerate(self._tiles):
            if index < visible:
                self._grid.addWidget(tile, index // self._cols, index % self._cols)
                tile.show()
            else:
                tile.hide()

        for row in range(MAX_TILES // 2):
            self._grid.setRowStretch(row, 1 if row < self._rows else 0)
        for column in range(MAX_TILES // 2):
            self._grid.setColumnStretch(column, 1 if column < self._cols else 0)

    def _assign(self) -> None:
        visible = self.per_page
        start = self._page * visible
        for index in range(MAX_TILES):
            tile = self._tiles[index]
            if index >= visible:
                tile.set_active(False)
                tile.set_camera(None, self._settings)
                continue
            position = start + index
            camera = self._cameras[position] if position < len(self._cameras) else None
            tile.set_camera(camera, self._settings)
            tile.set_active(camera is not None)
