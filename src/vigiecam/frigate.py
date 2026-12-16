"""Import de flux depuis un fichier de configuration Frigate (ou go2rtc)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .models import Camera, new_id

log = logging.getLogger(__name__)


@dataclass
class DiscoveredStream:
    """Un flux trouvé dans le fichier de configuration."""

    name: str
    url: str
    source: str  # « Frigate » ou « go2rtc »

    def to_camera(self) -> Camera:
        """Convertit le flux en caméra, en séparant identifiants et adresse."""
        parts = urlsplit(self.url)
        host = parts.hostname or ""
        port = parts.port or 554
        path = parts.path or "/"
        if parts.query:
            path = f"{path}?{parts.query}"
        template = f"{parts.scheme or 'rtsp'}://{{host}}:{{port}}{path}"
        return Camera(
            id=new_id(),
            name=self.name,
            brand="custom",
            host=host,
            port=port,
            username=parts.username or "",
            password=parts.password or "",
            custom_url=template,
            stream="main",
            transport="tcp",
        )


def _iter_paths(value) -> list[str]:
    """Extrait les URL RTSP d'une entrée go2rtc (chaîne ou liste)."""
    found: list[str] = []
    if isinstance(value, str):
        candidates = [value]
    elif isinstance(value, list):
        candidates = [str(item) for item in value]
    else:
        return found
    for candidate in candidates:
        candidate = candidate.strip()
        if candidate.startswith("ffmpeg:"):
            candidate = candidate[len("ffmpeg:"):].strip()
        if candidate.lower().startswith(("rtsp://", "rtsps://")):
            found.append(candidate)
    return found


def parse_config(path: Path) -> list[DiscoveredStream]:
    """Analyse un config.yml Frigate et retourne les flux RTSP exploitables."""
    import yaml

    text = path.read_text(encoding="utf-8", errors="replace")
    data = yaml.safe_load(text) or {}
    streams: list[DiscoveredStream] = []
    seen: set[tuple[str, str]] = set()

    def add(name: str, url: str, source: str) -> None:
        key = (name, url)
        if key in seen:
            return
        seen.add(key)
        streams.append(DiscoveredStream(name, url, source))

    # 1) sorties go2rtc (souvent les sous-flux « restream »)
    go2rtc = data.get("go2rtc") or {}
    for name, value in (go2rtc.get("streams") or {}).items():
        for url in _iter_paths(value):
            add(str(name), url, "go2rtc")

    # 2) caméras Frigate : ffmpeg.inputs[].path
    for name, config in (data.get("cameras") or {}).items():
        if not isinstance(config, dict):
            continue
        inputs = (config.get("ffmpeg") or {}).get("inputs") or []
        if isinstance(inputs, dict):
            inputs = [inputs]
        for item in inputs:
            url = ""
            if isinstance(item, dict):
                url = str(item.get("path") or "")
            elif isinstance(item, str):
                url = item
            if url.lower().startswith(("rtsp://", "rtsps://")):
                add(str(name), url, "Frigate")

    return streams
