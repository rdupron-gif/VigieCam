"""Mosaïque de vignettes : séparateurs redimensionnables, pagination, suspension.

La disposition vient de [vigiecam.layouts] : un arbre de séparateurs où chaque
feuille reçoit une vignette. Tous les traits se font glisser à la souris, et les
proportions obtenues sont mémorisées par disposition (`Settings.mosaic_state`).
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QByteArray, Qt, QTimer, Signal
from PySide6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from .. import layouts
from ..models import MAX_TILES, Camera, Settings
from ..vlc_backend import STATUS_PLAYING, VlcEngine
from .camera_tile import CameraTile

log = logging.getLogger(__name__)


class GridView(QWidget):
    """Vignettes réutilisées dans des séparateurs : aucun reparentage à l'affichage."""

    fullscreen_requested = Signal(str)
    edit_requested = Signal(str)
    notify = Signal(str)
    sizes_changed = Signal()

    HANDLE_WIDTH = 8

    def __init__(self, engine: VlcEngine, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._settings = settings
        self._cameras: list[Camera] = []
        self._arrangement = layouts.get(settings.layout)
        self._page = 0

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(10, 10, 10, 10)
        self._root.setSpacing(0)

        self._host: QWidget | None = None
        self._splitters: list[QSplitter] = []
        self._defaults: list[list[int]] = []
        self._panes: list[QWidget] = []
        self._sizes_ready = False

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self.sizes_changed)

        # Arrêt des flux hors écran : libVLC peut mettre une à deux secondes par
        # flux à rendre la main, on les arrête donc un par un sans figer la fenêtre.
        self._idle: list[CameraTile] = []
        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.setInterval(40)
        self._idle_timer.timeout.connect(self._drain_idle)

        self._tiles: list[CameraTile] = []
        for _index in range(MAX_TILES):
            tile = CameraTile(engine, settings, self)
            tile.fullscreen_requested.connect(self.fullscreen_requested)
            tile.edit_requested.connect(self.edit_requested)
            tile.notify.connect(self.notify)
            tile.hide()
            self._tiles.append(tile)

        self._build_tree()
        self._place_tiles()

    # ----- API -----------------------------------------------------------
    @property
    def page(self) -> int:
        return self._page

    @property
    def arrangement(self) -> layouts.Arrangement:
        return self._arrangement

    @property
    def per_page(self) -> int:
        return max(1, self._arrangement.leaves)

    def page_count(self) -> int:
        if not self._cameras:
            return 1
        return max(1, (len(self._cameras) + self.per_page - 1) // self.per_page)

    def set_cameras(self, cameras: list[Camera]) -> None:
        """Liste ordonnée des caméras à afficher (une par vignette, page par page)."""
        self._cameras = list(cameras)
        self._page = min(self._page, self.page_count() - 1)
        self._assign()

    def set_arrangement(self, key: str) -> None:
        """Change de disposition : l'arbre est reconstruit, les flux se relancent."""
        arrangement = layouts.get(key)
        if arrangement.key == self._arrangement.key:
            return
        self._arrangement = arrangement
        self._page = min(self._page, self.page_count() - 1)
        self._build_tree()
        self._place_tiles()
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
        self._idle_timer.stop()
        self._idle.clear()
        for tile in self._tiles:
            tile.shutdown()

    # ----- tailles des séparateurs ---------------------------------------
    def splitter_states(self) -> list[str]:
        """Positions actuelles des traits, converties en texte pour la config."""
        states: list[str] = []
        for splitter in self._splitters:
            try:
                states.append(bytes(splitter.saveState().toBase64()).decode("ascii"))
            except Exception:  # pragma: no cover - dépend de Qt
                log.warning("Lecture de la taille du séparateur impossible")
                states.append("")
        return states

    def reset_sizes(self) -> None:
        """Revient aux proportions d'usine de la disposition courante."""
        self._settings.mosaic_state.pop(self._arrangement.key, None)
        for index, splitter in enumerate(self._splitters):
            splitter.setSizes(self._defaults[index])
        self._save_timer.start()

    # ----- interne -------------------------------------------------------
    def _build_tree(self) -> None:
        """Reconstruit l'arbre des séparateurs de la disposition courante."""
        for tile in self._tiles:
            self._park(tile)
        self._splitters.clear()
        self._defaults.clear()
        self._panes.clear()

        if self._host is not None:
            self._root.removeWidget(self._host)
            self._host.setParent(None)
            self._host.deleteLater()
            self._host = None

        self._host = QWidget(self)
        self._host.setObjectName("MosaicHost")
        self._root.addWidget(self._host)

        box = QVBoxLayout(self._host)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self._build_node(self._arrangement.tree))
        self._sizes_ready = False
        if self.width() >= 120:
            # Reconstruction en cours d'utilisation : la taille est connue, on
            # applique tout de suite pour éviter un clin d'œil des vignettes.
            self._apply_sizes()
            # Les conteneurs neufs n'ont pas encore leur géométrie : on remet
            # les proportions une fois la mise en page faite.
            QTimer.singleShot(0, self._reapply_sizes)
        else:
            QTimer.singleShot(0, self._apply_sizes)

    def _build_node(self, node: layouts.Node) -> QWidget:
        assert self._host is not None
        if isinstance(node, layouts.Leaf):
            pane = QWidget(self._host)
            pane.setObjectName("MosaicPane")
            pane_layout = QVBoxLayout(pane)
            pane_layout.setContentsMargins(0, 0, 0, 0)
            pane_layout.setSpacing(0)
            self._panes.append(pane)
            return pane

        orientation = (
            Qt.Orientation.Horizontal if node.orientation == "h" else Qt.Orientation.Vertical
        )
        splitter = QSplitter(orientation, self._host)
        splitter.setObjectName("MosaicSplitter")
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(self.HANDLE_WIDTH)
        splitter.setOpaqueResize(True)

        weights = node.weights or tuple(1.0 for _ in node.children)
        defaults = self._pixel_sizes(weights)
        self._splitters.append(splitter)
        self._defaults.append(defaults)

        for index, child in enumerate(node.children):
            widget = self._build_node(child)
            splitter.addWidget(widget)
            splitter.setStretchFactor(index, max(1, int(round(weights[index] * 100))))
        splitter.setSizes(defaults)
        splitter.splitterMoved.connect(lambda *_args: self._save_timer.start())
        return splitter

    @staticmethod
    def _pixel_sizes(weights: tuple[float, ...]) -> list[int]:
        total = 1000
        sum_weights = sum(weights) or 1.0
        return [max(1, int(round(total * weight / sum_weights))) for weight in weights]

    def _restore_sizes(self) -> bool:
        """Remet les tailles mémorisées ; faux si aucune ne s'applique."""
        states = self._settings.mosaic_state.get(self._arrangement.key) or []
        applied = False
        for index, splitter in enumerate(self._splitters):
            if index >= len(states):
                break
            encoded = states[index]
            if not encoded:
                continue
            try:
                restored = splitter.restoreState(QByteArray.fromBase64(encoded.encode("ascii")))
            except Exception:  # pragma: no cover - état illisible
                restored = False
            if restored:
                applied = True
            else:
                log.warning(
                    "Tailles mémorisées illisibles pour la disposition %s", self._arrangement.key
                )
        return applied

    def _apply_sizes(self) -> None:
        """Applique les proportions une fois la mosaïque dimensionnée par la fenêtre."""
        if self._sizes_ready:
            return
        if self._splitters and self.width() < 120:
            return
        self._sizes_ready = True
        self._reapply_sizes()

    def _reapply_sizes(self) -> None:
        """Remet les proportions mémorisées (ou d'usine) sur l'arbre courant."""
        if self._restore_sizes():
            return
        for index, splitter in enumerate(self._splitters):
            splitter.setSizes(self._defaults[index])

    def _queue_idle(self, tile: CameraTile) -> None:
        """Met un flux hors écran en file d'arrêt (traitée hors du cycle d'affichage)."""
        if tile in self._idle:
            return
        self._idle.append(tile)
        if not self._idle_timer.isActive():
            self._idle_timer.start()

    def _drain_idle(self) -> None:
        if not self._idle:
            return
        tile = self._idle.pop(0)
        # Entre-temps la vignette a pu revenir à l'écran (changement de page) :
        # dans ce cas on ne coupe rien.
        if not tile.isVisible():
            tile.set_active(False)
            tile.set_camera(None, self._settings)
        if self._idle:
            self._idle_timer.start()

    def _park(self, tile: CameraTile) -> None:
        """Sort une vignette de l'arbre sans toucher au lecteur (replacée ensuite)."""
        if tile.parentWidget() is not self:
            tile.setParent(self)
        tile.hide()

    def _place_tiles(self) -> None:
        """Met les vignettes de la page dans les emplacements, les autres de côté."""
        visible = self.per_page
        for index, tile in enumerate(self._tiles):
            if index < visible:
                pane = self._panes[index]
                if tile.parentWidget() is not pane:
                    # La surface native survit au changement de parent : le flux
                    # continue de tourner, sans reconnexion.
                    tile.setParent(pane)
                    pane.layout().addWidget(tile)
                tile.show()
            else:
                self._park(tile)

    def showEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().showEvent(event)
        QTimer.singleShot(0, self._apply_sizes)

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        if not self._sizes_ready:
            QTimer.singleShot(0, self._apply_sizes)

    def _assign(self) -> None:
        visible = self.per_page
        start = self._page * visible
        for index in range(MAX_TILES):
            tile = self._tiles[index]
            if index >= visible:
                if tile.camera is not None:
                    self._queue_idle(tile)
                continue
            position = start + index
            camera = self._cameras[position] if position < len(self._cameras) else None
            tile.set_camera(camera, self._settings)
            tile.set_active(camera is not None)
