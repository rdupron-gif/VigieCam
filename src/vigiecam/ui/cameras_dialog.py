"""Gestion de la liste des caméras : ajout, édition, ordre, import / export."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import frigate, rtsp
from ..config import Store
from ..models import Settings
from ..vlc_backend import VlcEngine
from .camera_dialog import CameraDialog
from .widgets import divider, hint_label

log = logging.getLogger(__name__)


class CamerasDialog(QDialog):
    """Tableau des caméras configurées, modifié directement dans le magasin."""

    COLUMNS = ("Caméra", "Marque", "Adresse", "Flux", "Visible")

    def __init__(
        self,
        store: Store,
        engine: VlcEngine,
        settings: Settings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._engine = engine
        self._settings = settings
        self.changed = False

        self.setWindowTitle("Caméras")
        self.setMinimumSize(820, 480)
        self.setModal(True)
        self._build_ui()
        self._reload()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)

        self._table = QTableWidget(0, len(self.COLUMNS), self)
        self._table.setHorizontalHeaderLabels(self.COLUMNS)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(False)
        self._table.doubleClicked.connect(lambda _index: self._edit())
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, len(self.COLUMNS) - 1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(len(self.COLUMNS) - 1, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(len(self.COLUMNS) - 1, 74)
        root.addWidget(self._table, 1)

        self._summary = hint_label("")
        root.addWidget(self._summary)

        actions = QHBoxLayout()
        actions.setSpacing(6)

        add = QPushButton("Ajouter…")
        add.setProperty("variant", "primary")
        add.clicked.connect(self._add)
        edit = QPushButton("Modifier…")
        edit.clicked.connect(self._edit)
        duplicate = QPushButton("Dupliquer")
        duplicate.clicked.connect(self._duplicate)
        remove = QPushButton("Supprimer")
        remove.setProperty("variant", "danger")
        remove.clicked.connect(self._remove)
        up = QPushButton("▲")
        up.setFixedWidth(38)
        up.setToolTip("Monter dans l'ordre d'affichage")
        up.clicked.connect(lambda: self._move(-1))
        down = QPushButton("▼")
        down.setFixedWidth(38)
        down.setToolTip("Descendre dans l'ordre d'affichage")
        down.clicked.connect(lambda: self._move(1))

        actions.addWidget(add)
        actions.addWidget(edit)
        actions.addWidget(duplicate)
        actions.addWidget(remove)
        actions.addSpacing(10)
        actions.addWidget(up)
        actions.addWidget(down)
        actions.addStretch(1)
        root.addLayout(actions)

        root.addWidget(divider(vertical=False))

        io_row = QHBoxLayout()
        io_row.setSpacing(6)
        import_frigate = QPushButton("Importer depuis Frigate…")
        import_frigate.setToolTip("Lit un config.yml Frigate (ou go2rtc) et crée les caméras correspondantes.")
        import_frigate.clicked.connect(self._import_frigate)
        import_json = QPushButton("Importer un fichier…")
        import_json.clicked.connect(self._import_json)
        export_json = QPushButton("Exporter…")
        export_json.setToolTip("Sauvegarde la liste des caméras dans un fichier JSON.")
        export_json.clicked.connect(self._export_json)
        io_row.addWidget(import_frigate)
        io_row.addWidget(import_json)
        io_row.addWidget(export_json)
        io_row.addStretch(1)
        close = QPushButton("Fermer")
        close.clicked.connect(self.accept)
        io_row.addWidget(close)
        root.addLayout(io_row)

    # ------------------------------------------------------------------
    def _reload(self, select_id: str | None = None) -> None:
        cameras = self._store.sorted_cameras()
        self._table.setRowCount(len(cameras))
        for row, camera in enumerate(cameras):
            name_item = QTableWidgetItem(camera.display_name())
            name_item.setData(Qt.ItemDataRole.UserRole, camera.id)
            if not camera.enabled:
                name_item.setForeground(Qt.GlobalColor.gray)
            self._table.setItem(row, 0, name_item)
            self._table.setItem(row, 1, QTableWidgetItem(camera.brand_label))
            self._table.setItem(row, 2, QTableWidgetItem(f"{camera.host}:{camera.port}"))
            self._table.setItem(
                row, 3, QTableWidgetItem("Principal" if camera.stream == "main" else "Secondaire")
            )
            checkbox = QCheckBox()
            checkbox.setChecked(camera.enabled)
            checkbox.setToolTip("Décocher pour masquer la caméra de la mosaïque sans la supprimer.")
            checkbox.stateChanged.connect(lambda state, cam_id=camera.id: self._toggle_enabled(cam_id, state))
            self._table.setCellWidget(row, 4, checkbox)

            enabled_mark = "" if camera.enabled else " (masquée)"
            self._table.item(row, 0).setToolTip(
                f"{camera.display_name()}{enabled_mark}\n{rtsp.mask_credentials(camera.url())}"
            )

        visible = len(self._store.visible_cameras())
        self._summary.setText(
            f"{len(cameras)} caméra(s) configurée(s), {visible} affichée(s) dans la mosaïque. "
            "L'ordre de la liste est l'ordre d'affichage."
        )
        self._table.resizeRowsToContents()

        if select_id:
            for row in range(self._table.rowCount()):
                if self._table.item(row, 0).data(Qt.ItemDataRole.UserRole) == select_id:
                    self._table.selectRow(row)
                    break

    def _selected_id(self) -> str | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        item = self._table.item(row, 0)
        return str(item.data(Qt.ItemDataRole.UserRole)) if item else None

    # ------------------------------------------------------------------
    def _add(self) -> None:
        dialog = CameraDialog(self._engine, self._settings, None, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            camera = dialog.result_camera()
            if camera is not None:
                self._store.add(camera)
                self._store.save()
                self.changed = True
                self._reload(camera.id)

    def _edit(self) -> None:
        camera = self._store.get(self._selected_id() or "")
        if camera is None:
            return
        dialog = CameraDialog(self._engine, self._settings, camera, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated = dialog.result_camera()
            if updated is not None:
                self._store.update(updated)
                self._store.save()
                self.changed = True
                self._reload(updated.id)

    def _duplicate(self) -> None:
        camera = self._store.get(self._selected_id() or "")
        if camera is None:
            return
        clone = camera.copy()
        clone.id = f"{camera.id}-copie"
        from ..models import new_id

        clone.id = new_id()
        clone.name = f"{camera.display_name()} (copie)"
        self._store.add(clone)
        self._store.save()
        self.changed = True
        self._reload(clone.id)

    def _remove(self) -> None:
        camera = self._store.get(self._selected_id() or "")
        if camera is None:
            return
        answer = QMessageBox.question(
            self,
            "Supprimer la caméra",
            f"Supprimer « {camera.display_name()} » de la mosaïque ?",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._store.remove(camera.id)
            self._store.save()
            self.changed = True
            self._reload()

    def _move(self, delta: int) -> None:
        camera_id = self._selected_id()
        if camera_id and self._store.move(camera_id, delta):
            self._store.save()
            self.changed = True
            self._reload(camera_id)

    def _toggle_enabled(self, camera_id: str, state: int) -> None:
        camera = self._store.get(camera_id)
        if camera is None:
            return
        camera.enabled = state == int(Qt.CheckState.Checked.value)
        self._store.save()
        self.changed = True
        self._reload(camera_id)

    # ------------------------------------------------------------------
    def _import_frigate(self) -> None:
        start = str(Path.home())
        chosen, _filter = QFileDialog.getOpenFileName(
            self, "Config Frigate (config.yml)", start, "Configuration Frigate (*.yml *.yaml);;Tous les fichiers (*)"
        )
        if not chosen:
            return
        try:
            found = frigate.parse_config(Path(chosen))
        except Exception as exc:  # YAML invalide, fichier illisible…
            QMessageBox.critical(self, "Import impossible", f"Le fichier n'a pas pu être lu :\n{exc}")
            return
        if not found:
            QMessageBox.information(
                self,
                "Aucun flux RTSP",
                "Aucun flux RTSP n'a été trouvé dans ce fichier.\n\n"
                "Sont lus : les entrées « cameras → ffmpeg → inputs → path » et « go2rtc → streams ».",
            )
            return

        dialog = FrigateImportDialog(found, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        selected = dialog.selected_streams()
        added = 0
        for stream in selected:
            self._store.add(stream.to_camera())
            added += 1
        if added:
            self._store.save()
            self.changed = True
            self._reload()
        QMessageBox.information(self, "Import terminé", f"{added} caméra(s) ajoutée(s).")

    def _import_json(self) -> None:
        chosen, _filter = QFileDialog.getOpenFileName(
            self, "Importer des caméras", str(Path.home()), "Fichier JSON (*.json);;Tous les fichiers (*)"
        )
        if not chosen:
            return
        try:
            added = self._store.import_cameras(Path(chosen))
        except Exception as exc:
            QMessageBox.critical(self, "Import impossible", str(exc))
            return
        self._store.save()
        self.changed = True
        self._reload()
        QMessageBox.information(self, "Import terminé", f"{added} caméra(s) importée(s).")

    def _export_json(self) -> None:
        suggested = str(Path.home() / "vigiecam-cameras.json")
        chosen, _filter = QFileDialog.getSaveFileName(
            self, "Exporter les caméras", suggested, "Fichier JSON (*.json)"
        )
        if not chosen:
            return
        include = (
            QMessageBox.question(
                self,
                "Mots de passe",
                "Inclure les mots de passe en clair dans l'export ?\n\n"
                "Utile pour migrer vers un autre PC ; à éviter pour un fichier partagé.",
            )
            == QMessageBox.StandardButton.Yes
        )
        try:
            count = self._store.export_cameras(Path(chosen), include_passwords=include)
        except Exception as exc:
            QMessageBox.critical(self, "Export impossible", str(exc))
            return
        QMessageBox.information(self, "Export terminé", f"{count} caméra(s) exportée(s) dans :\n{chosen}")


class FrigateImportDialog(QDialog):
    """Sélection des flux trouvés dans un config.yml Frigate."""

    def __init__(self, streams: list[frigate.DiscoveredStream], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._streams = streams
        self._boxes: list[tuple[QCheckBox, frigate.DiscoveredStream]] = []

        self.setWindowTitle("Importer depuis Frigate")
        self.setMinimumSize(640, 460)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)
        root.addWidget(hint_label(
            f"{len(streams)} flux RTSP trouvés. Décoche ceux dont tu n'as pas besoin — "
            "les flux go2rtc sont souvent des sous-flux plus légers, idéaux pour les mosaïques."
        ))

        from PySide6.QtWidgets import QScrollArea

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(2, 2, 2, 2)
        container_layout.setSpacing(4)

        for stream in streams:
            box = QCheckBox(f"{stream.name}   [{stream.source}]   {rtsp.mask_credentials(stream.url)}")
            box.setChecked(True)
            container_layout.addWidget(box)
            self._boxes.append((box, stream))
        container_layout.addStretch(1)
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        all_button = QPushButton("Tout cocher")
        all_button.clicked.connect(lambda: self._set_all(True))
        none_button = QPushButton("Tout décocher")
        none_button.clicked.connect(lambda: self._set_all(False))
        buttons.addWidget(all_button)
        buttons.addWidget(none_button)
        buttons.addStretch(1)
        cancel = QPushButton("Annuler")
        cancel.clicked.connect(self.reject)
        accept = QPushButton("Importer")
        accept.setProperty("variant", "primary")
        accept.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(accept)
        root.addLayout(buttons)

    def _set_all(self, checked: bool) -> None:
        for box, _stream in self._boxes:
            box.setChecked(checked)

    def selected_streams(self) -> list[frigate.DiscoveredStream]:
        return [stream for box, stream in self._boxes if box.isChecked()]
