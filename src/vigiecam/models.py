"""Modèles de données : caméras et réglages de l'application."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, replace
from typing import Any

from . import brands, layouts, rtsp

STREAMS = ("main", "sub")
TRANSPORTS = ("tcp", "udp")

MAX_TILES = 16

VOUT_MODULES: dict[str, str] = {
    "auto": "Automatique (Direct3D 11)",
    "direct3d11": "Direct3D 11 (GPU, recommandé)",
    "direct3d9": "Direct3D 9 (anciens GPU)",
    "directdraw": "DirectDraw (compatibilité)",
    "wingdi": "GDI / wingdi (sans accélération)",
}

LATENCY_PROFILES: dict[str, dict[str, Any]] = {
    "ultra": {
        "label": "Ultra-réactive (~150 ms)",
        "caching": 150,
        "detail": "Idéal en réseau local filaire. Peut saccader en Wi-Fi instable.",
    },
    "balanced": {
        "label": "Équilibrée (~400 ms)",
        "caching": 400,
        "detail": "Bon compromis latence / stabilité, recommandé par défaut.",
    },
    "stable": {
        "label": "Très stable (~1 s)",
        "caching": 1000,
        "detail": "Pour les liens Wi-Fi ou distants qui décrochent.",
    },
}


def new_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class Camera:
    """Une caméra telle que saisie par l'utilisateur (mot de passe en clair en mémoire)."""

    id: str = field(default_factory=new_id)
    name: str = ""
    brand: str = "hikvision"
    host: str = ""
    port: int = 554
    username: str = ""
    password: str = ""
    channel: int = 1
    stream: str = "main"
    transport: str = "tcp"
    custom_url: str = ""
    enabled: bool = True
    order: int = 0

    # ----- dérivés -------------------------------------------------------
    def url(self) -> str:
        return rtsp.build_url(self)

    def display_name(self) -> str:
        return (self.name or self.host or "Caméra").strip()

    @property
    def brand_label(self) -> str:
        return brands.get(self.brand).label

    def copy(self) -> "Camera":
        return replace(self)

    # ----- sérialisation -------------------------------------------------
    def to_dict(self, *, include_password: bool = True) -> dict[str, Any]:
        data = {
            "id": self.id,
            "name": self.name,
            "brand": self.brand,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "channel": self.channel,
            "stream": self.stream,
            "transport": self.transport,
            "custom_url": self.custom_url,
            "enabled": self.enabled,
            "order": self.order,
        }
        if include_password:
            data["password"] = self.password
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Camera":
        def as_int(value: Any, fallback: int) -> int:
            try:
                return int(value)
            except (TypeError, ValueError):
                return fallback

        brand = str(data.get("brand") or "hikvision")
        if brand not in {b.key for b in brands.BRANDS}:
            brand = brands.CUSTOM_KEY
        stream = str(data.get("stream") or "main")
        transport = str(data.get("transport") or "tcp")
        return cls(
            id=str(data.get("id") or new_id()),
            name=str(data.get("name") or ""),
            brand=brand,
            host=str(data.get("host") or ""),
            port=as_int(data.get("port"), brands.get(brand).default_port or 554),
            username=str(data.get("username") or ""),
            password=str(data.get("password") or ""),
            channel=max(1, as_int(data.get("channel"), 1)),
            stream=stream if stream in STREAMS else "main",
            transport=transport if transport in TRANSPORTS else "tcp",
            custom_url=str(data.get("custom_url") or ""),
            enabled=bool(data.get("enabled", True)),
            order=as_int(data.get("order"), 0),
        )


@dataclass
class Settings:
    """Réglages globaux, persistés dans le même fichier que les caméras."""

    layout: str = layouts.DEFAULT_KEY
    latency: str = "balanced"
    hardware_decode: bool = True
    vout: str = "auto"
    rotate_pages: bool = False
    rotate_seconds: int = 30
    always_on_top: bool = False
    close_to_tray: bool = True
    start_minimized: bool = False
    autostart: bool = False
    mute_all: bool = False
    snapshot_dir: str = ""
    window_geometry: str = ""
    last_page: int = 0
    # Tailles des séparateurs, par disposition (`QSplitter.saveState` en base64).
    mosaic_state: dict[str, list[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Les anciennes configurations contenaient « 3 × 3 » : on garde la clé.
        self.layout = layouts.get(self.layout).key

    # ----- helpers -------------------------------------------------------
    @property
    def caching(self) -> int:
        return int(LATENCY_PROFILES.get(self.latency, LATENCY_PROFILES["balanced"])["caching"])

    @property
    def arrangement(self) -> layouts.Arrangement:
        return layouts.get(self.layout)

    def to_dict(self) -> dict[str, Any]:
        return {
            "layout": layouts.get(self.layout).key,
            "latency": self.latency if self.latency in LATENCY_PROFILES else "balanced",
            "hardware_decode": self.hardware_decode,
            "vout": self.vout if self.vout in VOUT_MODULES else "auto",
            "rotate_pages": self.rotate_pages,
            "rotate_seconds": max(5, int(self.rotate_seconds or 30)),
            "always_on_top": self.always_on_top,
            "close_to_tray": self.close_to_tray,
            "start_minimized": self.start_minimized,
            "autostart": self.autostart,
            "mute_all": self.mute_all,
            "snapshot_dir": self.snapshot_dir,
            "window_geometry": self.window_geometry,
            "last_page": max(0, int(self.last_page or 0)),
            "mosaic_state": {
                str(key): [str(item) for item in value]
                for key, value in self.mosaic_state.items()
                if isinstance(value, (list, tuple))
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        defaults = cls()
        if not isinstance(data, dict):
            return defaults

        def as_bool(key: str) -> bool:
            return bool(data.get(key, getattr(defaults, key)))

        def as_int(key: str) -> int:
            try:
                return int(data.get(key, getattr(defaults, key)))
            except (TypeError, ValueError):
                return int(getattr(defaults, key))

        layout = layouts.get(str(data.get("layout") or defaults.layout)).key
        latency = str(data.get("latency") or defaults.latency)
        if latency not in LATENCY_PROFILES:
            latency = defaults.latency

        raw_state = data.get("mosaic_state")
        mosaic_state: dict[str, list[str]] = {}
        if isinstance(raw_state, dict):
            for key, value in raw_state.items():
                if isinstance(value, (list, tuple)) and value:
                    mosaic_state[layouts.get(str(key)).key] = [str(item) for item in value]

        return cls(
            layout=layout,
            latency=latency,
            hardware_decode=as_bool("hardware_decode"),
            vout=str(data.get("vout") or defaults.vout),
            rotate_pages=as_bool("rotate_pages"),
            rotate_seconds=max(5, as_int("rotate_seconds")),
            always_on_top=as_bool("always_on_top"),
            close_to_tray=as_bool("close_to_tray"),
            start_minimized=as_bool("start_minimized"),
            autostart=as_bool("autostart"),
            mute_all=as_bool("mute_all"),
            snapshot_dir=str(data.get("snapshot_dir") or ""),
            window_geometry=str(data.get("window_geometry") or ""),
            last_page=max(0, as_int("last_page")),
            mosaic_state=mosaic_state,
        )
