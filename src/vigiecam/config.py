"""Persistance de la configuration : caméras + réglages dans %APPDATA%\\VigieCam."""

from __future__ import annotations

import json
import logging
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from . import paths, secrets
from .models import Camera, Settings, new_id

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1


@dataclass
class Store:
    """Contenu du fichier de configuration, avec sauvegarde atomique."""

    cameras: list[Camera] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    path: Path = field(default_factory=paths.config_path)
    dirty: bool = False

    def __post_init__(self) -> None:
        self.path = Path(self.path)

    # ----- chargement / sauvegarde ---------------------------------------
    @classmethod
    def load(cls, path: Path | None = None) -> "Store":
        target = Path(path) if path else paths.config_path()
        store = cls(path=target)
        if not target.exists():
            return store
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            log.error("Configuration illisible (%s) : %s", target, exc)
            backup = target.with_suffix(target.suffix + ".corrompu")
            try:
                shutil.copy2(target, backup)
                log.error("Sauvegarde de sécurité écrite dans %s", backup)
            except OSError:
                pass
            return store

        store.settings = Settings.from_dict(raw.get("settings", {}))
        for item in raw.get("cameras", []):
            if not isinstance(item, dict):
                continue
            camera = Camera.from_dict(item)
            camera.password = secrets.unprotect(str(item.get("password") or ""))
            store.cameras.append(camera)
        store._reindex()
        return store

    def save(self) -> bool:
        """Écrit le fichier de configuration (écriture atomique)."""
        payload: dict[str, Any] = {
            "version": SCHEMA_VERSION,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "settings": self.settings.to_dict(),
            "cameras": [
                {**cam.to_dict(include_password=False), "password": secrets.protect(cam.password)}
                for cam in self.sorted_cameras()
            ],
        }
        tmp = self.path.with_suffix(".json.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            self.dirty = False
            return True
        except OSError as exc:
            log.error("Impossible d'écrire %s : %s", self.path, exc)
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return False

    # ----- gestion de la liste -------------------------------------------
    def sorted_cameras(self) -> list[Camera]:
        return sorted(self.cameras, key=lambda cam: (cam.order, cam.name.lower()))

    def visible_cameras(self) -> list[Camera]:
        return [cam for cam in self.sorted_cameras() if cam.enabled]

    def get(self, camera_id: str) -> Camera | None:
        return next((cam for cam in self.cameras if cam.id == camera_id), None)

    def add(self, camera: Camera) -> Camera:
        camera.order = len(self.cameras)
        self.cameras.append(camera)
        self.dirty = True
        return camera

    def update(self, camera: Camera) -> None:
        for index, existing in enumerate(self.cameras):
            if existing.id == camera.id:
                camera.order = existing.order
                self.cameras[index] = camera
                self.dirty = True
                return
        self.add(camera)

    def remove(self, camera_id: str) -> bool:
        before = len(self.cameras)
        self.cameras = [cam for cam in self.cameras if cam.id != camera_id]
        self._reindex()
        self.dirty = len(self.cameras) != before
        return self.dirty

    def move(self, camera_id: str, delta: int) -> bool:
        ordered = self.sorted_cameras()
        index = next((i for i, cam in enumerate(ordered) if cam.id == camera_id), None)
        if index is None:
            return False
        target = max(0, min(len(ordered) - 1, index + delta))
        if target == index:
            return False
        ordered.insert(target, ordered.pop(index))
        for position, cam in enumerate(ordered):
            cam.order = position
        self.dirty = True
        return True

    def _reindex(self) -> None:
        for position, cam in enumerate(self.sorted_cameras()):
            cam.order = position

    # ----- import / export -----------------------------------------------
    def export_cameras(self, target: Path, *, include_passwords: bool = False) -> int:
        """Exporte la liste des caméras (mots de passe en clair si demandé)."""
        data = {
            "version": SCHEMA_VERSION,
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "passwords_included": include_passwords,
            "cameras": [
                cam.to_dict(include_password=False) | (
                    {"password": cam.password} if include_passwords else {}
                )
                for cam in self.sorted_cameras()
            ],
        }
        target.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return len(self.cameras)

    def import_cameras(self, source: Path, *, replace_all: bool = False) -> int:
        """Ajoute (ou remplace) les caméras d'un fichier d'export. Retourne le nombre ajouté."""
        raw = json.loads(source.read_text(encoding="utf-8"))
        items = raw.get("cameras", raw if isinstance(raw, list) else [])
        if replace_all:
            self.cameras.clear()
        existing = {cam.id for cam in self.cameras}
        added = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            camera = Camera.from_dict(item)
            camera.password = str(item.get("password") or "")
            if camera.id in existing:
                camera.id = new_id()
            self.add(camera)
            added += 1
        return added
