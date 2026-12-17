"""Moteur vidéo basé sur libVLC : un lecteur par vignette, rendu matériel dans la fenêtre Qt."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from . import paths
from .models import Camera, Settings

log = logging.getLogger(__name__)

# États exposés à l'interface.
STATUS_OFF = "off"
STATUS_CONNECTING = "connecting"
STATUS_PLAYING = "playing"
STATUS_ERROR = "error"

_RETRY_DELAYS = (2, 4, 8, 15)


def _candidate_vlc_dirs() -> list[Path]:
    """Dossiers VLC plausibles : variable d'environnement, embarqué, puis installations système."""
    candidates: list[Path] = []
    override = os.environ.get("VIGIECAM_VLC_DIR")
    if override:
        candidates.append(Path(override))
    for root in (paths.bundle_dir(), paths.app_dir()):
        candidates += [root / "vlc", root]
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432"):
        base = os.environ.get(env)
        if base:
            candidates.append(Path(base) / "VideoLAN" / "VLC")
    return candidates


def is_remote_session() -> bool:
    """Vrai si la session Windows est distante (RDP), où Direct3D est souvent indisponible."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        return bool(ctypes.windll.user32.GetSystemMetrics(0x1000))  # SM_REMOTESESSION
    except Exception:  # pragma: no cover - dépend de l'OS
        return False


def find_vlc() -> tuple[Path, Path] | None:
    """Retourne (dossier libvlc, dossier plugins) ou None si VLC est introuvable."""
    for directory in _candidate_vlc_dirs():
        dll = directory / "libvlc.dll"
        plugins = directory / "plugins"
        if dll.is_file() and plugins.is_dir():
            return dll, plugins
    return None


def _configure_vlc_environment() -> bool:
    found = find_vlc()
    if not found:
        return False
    dll, plugins = found
    vlc_dir = dll.parent
    os.environ["PYTHON_VLC_LIB_PATH"] = str(dll)
    os.environ["PYTHON_VLC_MODULE_PATH"] = str(plugins)
    if sys.platform == "win32":
        # libvlc.dll dépend de libvlccore.dll et des plugins : Windows doit
        # pouvoir les résoudre depuis le dossier du moteur.
        os.environ["PATH"] = str(vlc_dir) + os.pathsep + os.environ.get("PATH", "")
        try:
            os.add_dll_directory(str(vlc_dir))
        except (AttributeError, OSError):  # pragma: no cover - vieux Windows
            pass
    return True


class VlcEngine(QObject):
    """Instance libVLC partagée par tous les lecteurs."""

    def __init__(self, settings: Settings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._instance = None
        self.error: str = ""
        self._load()

    # ------------------------------------------------------------------
    @property
    def available(self) -> bool:
        return self._instance is not None

    @property
    def instance(self):
        return self._instance

    def _load(self) -> None:
        if not _configure_vlc_environment():
            self.error = (
                "libVLC est introuvable. Installe VLC (videolan.org) ou remets le dossier « vlc » "
                "à côté de VigieCam.exe."
            )
            log.error(self.error)
            return
        try:
            import vlc  # import tardif : dépend du chemin des DLL défini juste avant
        except Exception as exc:  # pragma: no cover - dépend de l'installation
            self.error = f"Le module python-vlc n'a pas pu être chargé : {exc}"
            log.exception(self.error)
            return

        self._vlc = vlc
        args = self._instance_args()
        try:
            self._instance = vlc.Instance(args) if args else vlc.Instance()
        except Exception as exc:  # pragma: no cover
            self.error = f"Initialisation de libVLC impossible : {exc}"
            log.exception(self.error)
            self._instance = None
            return
        if self._instance is None:
            self.error = "libVLC n'a pas pu démarrer (instance nulle)."
            log.error(self.error)
            return
        log.info("libVLC %s initialisé", vlc.libvlc_get_version().decode(errors="replace"))

    def _instance_args(self) -> list[str]:
        args = [
            "--intf=dummy",
            "--no-video-title-show",
            "--quiet",
            "--quiet",
            "--no-stats",
            "--no-snapshot-preview",
            "--no-keyboard-events",
            "--no-mouse-events",
        ]
        args.append("--avcodec-hw=any" if self._settings.hardware_decode else "--avcodec-hw=none")
        vout = self._settings.vout or "auto"
        if vout == "auto" and is_remote_session():
            # En session distante, Direct3D échoue souvent : DirectDraw reste fiable.
            vout = "directdraw"
            log.info("Session distante détectée : moteur d'affichage DirectDraw")
        if vout != "auto":
            args.append(f"--vout={vout}")
        return args

    # ------------------------------------------------------------------
    def create_player(self) -> "CameraPlayer":
        return CameraPlayer(self)


class CameraPlayer(QObject):
    """Lecteur d'une caméra : attachement à une fenêtre, reconnexion, capture."""

    status_changed = Signal(str)  # STATUS_*

    POLL_MS = 350
    WATCHDOG_MS = 25_000

    def __init__(self, engine: VlcEngine) -> None:
        super().__init__()
        self._engine = engine
        self._vlc = engine._vlc if engine.available else None
        self._player = engine.instance.media_player_new() if engine.available else None
        self._media = None
        self._camera: Camera | None = None
        self._settings: Settings | None = None
        self._hwnd: int = 0
        self._status = STATUS_OFF
        self._retry_index = 0
        self._active = False
        self._muted = True
        self._last_time = -1
        self._last_progress_at = 0
        self._novideo_restarts = 0

        self._poll = QTimer(self)
        self._poll.setInterval(self.POLL_MS)
        self._poll.timeout.connect(self._tick)

        self._retry = QTimer(self)
        self._retry.setSingleShot(True)
        self._retry.timeout.connect(self._restart)

        if self._player is None:
            self._status = STATUS_ERROR

    # ------------------------------------------------------------------
    @property
    def status(self) -> str:
        return self._status

    @property
    def available(self) -> bool:
        return self._player is not None

    def attach(self, hwnd: int) -> None:
        """Indique la fenêtre native dans laquelle libVLC doit dessiner."""
        self._hwnd = int(hwnd or 0)
        if self._player is not None and self._hwnd:
            try:
                if sys.platform == "win32":
                    self._player.set_hwnd(self._hwnd)
                else:  # pragma: no cover - l'application cible Windows
                    self._player.set_xwindow(self._hwnd)
            except Exception:
                log.exception("Attachement de la surface vidéo impossible")

    def start(self, camera: Camera, settings: Settings) -> None:
        """Démarre la lecture de la caméra (relance le flux courant si besoin)."""
        self._camera = camera
        self._settings = settings
        self._active = True
        self._retry_index = 0
        self._retry.stop()
        self._restart()

    def stop(self) -> None:
        """Arrête la lecture et libère le média."""
        self._active = False
        self._poll.stop()
        self._retry.stop()
        if self._player is not None:
            try:
                self._player.stop()
            except Exception:
                log.exception("Arrêt du lecteur impossible")
        self._release_media()
        self._set_status(STATUS_OFF)

    def release(self) -> None:
        """Libère complètement le lecteur (fin de vie de la vignette)."""
        self.stop()
        if self._player is not None:
            try:
                self._player.release()
            except Exception:
                log.exception("Libération du lecteur impossible")
            self._player = None

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        if self._player is not None:
            try:
                self._player.audio_set_mute(self._muted)
                if not self._muted:
                    self._player.audio_set_volume(100)
            except Exception:
                pass

    @property
    def muted(self) -> bool:
        return self._muted

    def has_vout(self) -> bool:
        """Vrai lorsqu'une sortie vidéo existe."""
        if self._player is None:
            return False
        try:
            return bool(self._player.has_vout())
        except Exception:
            return False

    def is_streaming(self, camera: Camera | None, hwnd: int) -> bool:
        """Vrai si ce flux tourne déjà dans cette surface (rien à relancer)."""
        if camera is None or self._player is None or not self._active:
            return False
        if self._camera is None or self._camera.id != camera.id:
            return False
        if int(hwnd or 0) != int(self._hwnd or 0):
            return False
        return self._status in (STATUS_PLAYING, STATUS_CONNECTING)

    def is_embedded(self) -> bool:
        """Vrai si l'image est bien rendue *dans* notre surface (et non dans une fenêtre VLC).

        libVLC peut renoncer à s'imbriquer (pilote graphique, session distante) et ouvrir sa
        propre fenêtre : on détecte ce cas en cherchant la fenêtre enfant de la surface.
        """
        if not self.has_vout():
            return False
        if not self._hwnd or sys.platform != "win32":
            return True
        try:
            import ctypes

            child = ctypes.windll.user32.GetWindow(ctypes.c_void_p(self._hwnd), 5)  # GW_CHILD
            return bool(child)
        except Exception:
            return True

    def snapshot(self, target: Path) -> bool:
        """Capture l'image courante au format PNG/JPEG."""
        if self._player is None or self._status != STATUS_PLAYING:
            return False
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            code = self._player.video_take_snapshot(0, str(target), 0, 0)
            return code == 0 and target.exists()
        except Exception:
            log.exception("Capture impossible")
            return False

    # ------------------------------------------------------------------
    def _media_options(self, camera: Camera, settings: Settings) -> list[str]:
        caching = settings.caching
        options = [
            f":network-caching={caching}",
            f":live-caching={caching}",
            ":clock-jitter=0",
            ":clock-synchro=0",
        ]
        if camera.transport == "tcp":
            options.append(":rtsp-tcp")
        if not settings.hardware_decode:
            options.append(":avcodec-hw=none")
        return options

    def _restart(self) -> None:
        if not self._active or self._camera is None or self._settings is None or self._player is None:
            return
        self._release_media()
        url = self._camera.url()
        if not url:
            self._set_status(STATUS_ERROR)
            return
        try:
            media = self._engine.instance.media_new(url)
            for option in self._media_options(self._camera, self._settings):
                media.add_option(option)
            self._media = media
            self._player.set_media(media)
            if self._hwnd:
                self.attach(self._hwnd)
            self._player.audio_set_mute(True if self._muted else False)
            self._last_time = -1
            self._last_progress_at = _now_ms()
            self._set_status(STATUS_CONNECTING)
            if self._player.play() == -1:
                self._schedule_retry()
                return
            self._poll.start()
        except Exception:
            log.exception("Démarrage du flux impossible")
            self._schedule_retry()

    def _release_media(self) -> None:
        if self._media is not None:
            try:
                self._media.release()
            except Exception:
                pass
            self._media = None

    def _schedule_retry(self) -> None:
        if not self._active:
            return
        self._poll.stop()
        delay = _RETRY_DELAYS[min(self._retry_index, len(_RETRY_DELAYS) - 1)]
        self._retry_index += 1
        self._set_status(STATUS_ERROR)
        self._retry.start(delay * 1000)

    def _set_status(self, status: str) -> None:
        if status != self._status:
            self._status = status
            self.status_changed.emit(status)

    def _tick(self) -> None:
        if self._player is None:
            return
        state = None
        try:
            state = self._player.get_state()
        except Exception:
            return
        vlc_mod = self._vlc
        if state in (vlc_mod.State.Playing,):
            if self._status != STATUS_PLAYING:
                self._retry_index = 0
                self._set_status(STATUS_PLAYING)
            self._check_watchdog()
        elif state in (vlc_mod.State.Buffering, vlc_mod.State.Opening):
            self._set_status(STATUS_CONNECTING)
        elif state in (vlc_mod.State.Error,):
            log.warning("Flux en erreur : %s", self._camera.display_name() if self._camera else "?")
            self._schedule_retry()
        elif state in (vlc_mod.State.Ended, vlc_mod.State.Stopped) and self._active:
            self._schedule_retry()

    def _check_watchdog(self) -> None:
        """Redémarre le flux si la lecture est figée, ou joue sans afficher d'image."""
        now = _now_ms()
        if not self.is_embedded():
            # Flux accepté mais aucune image dans la vignette (SPS/PPS manquants, moteur
            # graphique en échec…).
            if now - self._last_progress_at > self.WATCHDOG_MS and self._novideo_restarts < 3:
                self._novideo_restarts += 1
                log.warning(
                    "Lecture sans image depuis %s s, redémarrage du flux : %s",
                    self.WATCHDOG_MS // 1000,
                    self._camera.display_name() if self._camera else "?",
                )
                self._last_progress_at = now
                self._restart()
            return
        self._novideo_restarts = 0
        try:
            current = self._player.get_time()
        except Exception:
            return
        if current != self._last_time and current >= 0:
            self._last_time = current
            self._last_progress_at = now
            return
        if current > 0 and now - self._last_progress_at > self.WATCHDOG_MS:
            log.info("Flux figé, redémarrage : %s", self._camera.display_name() if self._camera else "?")
            self._last_progress_at = now
            self._restart()


def _now_ms() -> int:
    from PySide6.QtCore import QDateTime

    return int(QDateTime.currentMSecsSinceEpoch())
