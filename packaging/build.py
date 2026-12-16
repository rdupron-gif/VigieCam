"""Construction de l'exécutable Windows autonome de VigieCam.

    python packaging/build.py                 # compilation complète
    python packaging/build.py --full-plugins  # embarque tous les greffons VLC (plus lourd)

Produit ``dist/VigieCam/VigieCam.exe`` avec son moteur libVLC dans ``dist/VigieCam/vlc``.
"""

from __future__ import annotations

import argparse
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "build" / "resources"
DIST_ROOT = ROOT / "dist"
APP_NAME = "VigieCam"
VERSION = "1.0.0"

# --- greffons VLC conservés (lecture RTSP, H.264/H.265/MJPEG, audio, rendu écran) ---
# Les noms sont ceux des fichiers du dossier plugins de VLC, sans « lib » ni « _plugin.dll ».
KEEP = {
    "access": {
        "filesystem", "http", "https", "live555", "rtp", "tcp", "udp", "sdp", "satip",
    },
    "codec": {
        "avcodec", "dav1d", "faad", "opus", "mpg123", "araw", "g711", "lpcm", "adpcm",
        "rawvideo", "d3d11va", "dxva2", "mft", "spdif", "ddummy", "edummy",
    },
    "demux": {
        "ts", "mp4", "mkv", "avi", "asf", "ps", "es", "h26x", "mjpeg", "mpgv", "rawaud",
        "rawvid", "mod", "wav",
    },
    "video_output": {"direct3d11", "direct3d9", "directdraw", "wingdi", "vmem"},
    "audio_output": {"wasapi", "directsound", "mmdevice", "waveout", "adummy", "amem"},
    "audio_filter": {
        "audio_format", "samplerate", "speex_resampler", "ugly_resampler",
        "trivial_channel_mixer", "simple_channel_mixer", "mono", "gain", "scaletempo",
    },
    "keystore": {"memory_keystore", "file_keystore"},
    "logger": {"console_logger", "file_logger"},
}
KEEP_DIRS = {
    "packetizer", "video_chroma", "video_filter", "audio_mixer", "misc", "d3d11", "d3d9",
}


def log(message: str) -> None:
    print(f"[build] {message}", flush=True)


def find_vlc() -> Path:
    """Localise l'installation VLC servant de source au moteur embarqué."""
    candidates = []
    for env in ("VLC_HOME", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432"):
        base = os.environ.get(env)
        if base:
            candidates.append(Path(base) / "VideoLAN" / "VLC" if env != "VLC_HOME" else Path(base))
    candidates.append(Path(r"C:\Program Files\VideoLAN\VLC"))
    for candidate in candidates:
        if (candidate / "libvlc.dll").is_file() and (candidate / "plugins").is_dir():
            return candidate
    raise SystemExit("VLC introuvable : installe VLC 64 bits pour construire l'exécutable.")


def make_icon() -> Path:
    """Génère l'icône .ico (PNG multi-tailles) depuis le dessin de l'application."""
    sys.path.insert(0, str(ROOT / "src"))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtWidgets import QApplication

    from vigiecam.ui import icons

    QApplication.instance() or QApplication([])
    sizes = (16, 24, 32, 48, 64, 128, 256)
    payloads: list[bytes] = []
    for size in sizes:
        pixmap = icons.app_icon().pixmap(size, size)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        pixmap.save(buffer, "PNG")
        payloads.append(bytes(buffer.data()))
        buffer.close()

    ASSETS.mkdir(parents=True, exist_ok=True)
    target = ASSETS / "vigiecam.ico"
    header = struct.pack("<HHH", 0, 1, len(sizes))
    entries = b""
    offset = len(header) + 16 * len(sizes)
    for size, payload in zip(sizes, payloads):
        entries += struct.pack(
            "<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(payload), offset
        )
        offset += len(payload)
    target.write_bytes(header + entries + b"".join(payloads))
    log(f"icône générée : {target}")
    return target


def make_version_file() -> Path:
    """Informations de version affichées dans les propriétés du .exe."""
    ASSETS.mkdir(parents=True, exist_ok=True)
    target = ASSETS / "version_info.txt"
    numbers = tuple(int(part) for part in VERSION.split(".")) + (0,)
    target.write_text(
        "VSVersionInfo(\n"
        f"  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0,\n"
        "                  OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        "  kids=[\n"
        "    StringFileInfo([StringTable('040C04B0', [\n"
        f"      StringStruct('CompanyName', '{APP_NAME}'),\n"
        f"      StringStruct('FileDescription', 'Visualisation de caméras RTSP'),\n"
        f"      StringStruct('FileVersion', '{VERSION}'),\n"
        f"      StringStruct('InternalName', '{APP_NAME}'),\n"
        f"      StringStruct('LegalCopyright', 'Licence MIT'),\n"
        f"      StringStruct('OriginalFilename', '{APP_NAME}.exe'),\n"
        f"      StringStruct('ProductName', '{APP_NAME}'),\n"
        f"      StringStruct('ProductVersion', '{VERSION}')])]),\n"
        "    VarFileInfo([VarStruct('Translation', [1036, 1200])])\n"
        "  ]\n"
        ")\n",
        encoding="utf-8",
    )
    return target


def run_pyinstaller(icon: Path, version_file: Path) -> None:
    excludes = [
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
        "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQml", "PySide6.QtQuickWidgets",
        "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtCharts",
        "PySide6.QtDataVisualization", "PySide6.QtBluetooth", "PySide6.QtPositioning",
        "PySide6.QtSerialPort", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner",
        "PySide6.QtHelp", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.Qt3DCore",
        "PySide6.QtSensors", "PySide6.QtNfc", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
        "PySide6.QtStateMachine", "PySide6.QtTextToSpeech", "PySide6.QtWebChannel",
        "PySide6.QtWebSockets", "PySide6.QtHttpServer", "PySide6.QtGraphs",
        "PySide6.QtGraphsWidgets", "PySide6.QtSpatialAudio", "PySide6.QtSvgWidgets",
        "tkinter", "unittest", "pydoc", "email", "http.server", "xmlrpc",
    ]
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed",
        "--name", APP_NAME,
        "--distpath", str(DIST_ROOT),
        "--workpath", str(ROOT / "build" / "pyinstaller"),
        "--specpath", str(ROOT / "build"),
        "--paths", str(ROOT / "src"),
        "--icon", str(icon),
        "--version-file", str(version_file),
    ]
    for module in excludes:
        command += ["--exclude-module", module]
    command.append(str(ROOT / "packaging" / "entry.py"))
    log("PyInstaller en cours (plusieurs minutes)…")
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode != 0:
        raise SystemExit(f"PyInstaller a échoué (code {result.returncode}).")


def _plugin_stem(filename: str) -> str:
    stem = filename
    if stem.startswith("lib"):
        stem = stem[3:]
    return stem.replace("_plugin.dll", "").replace(".dll", "")


def check_keep_lists(source_plugins: Path) -> None:
    """Signale les noms de greffons listés qui n'existent pas (protection contre les fautes de frappe)."""
    for category, names in KEEP.items():
        directory = source_plugins / category
        available = {_plugin_stem(item.name) for item in directory.glob("*.dll")}
        missing = names - available
        if missing:
            raise SystemExit(
                f"Greffons introuvables dans {category} : {', '.join(sorted(missing))}"
            )


def copy_vlc(vlc_home: Path, full: bool = True) -> None:
    target = DIST_ROOT / APP_NAME / "vlc"
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for name in ("libvlc.dll", "libvlccore.dll"):
        shutil.copy2(vlc_home / name, target / name)

    source_plugins = vlc_home / "plugins"
    if not full:
        check_keep_lists(source_plugins)
    copied = 0
    skipped = 0
    for directory in sorted(source_plugins.iterdir()):
        if not directory.is_dir():
            continue
        name = directory.name
        destination = target / "plugins" / name
        if full:
            shutil.copytree(directory, destination)
            copied += len(list(destination.glob("*.dll")))
            continue
        if name in KEEP_DIRS:
            shutil.copytree(directory, destination)
            copied += len(list(destination.glob("*.dll")))
            continue
        keep_files = KEEP.get(name)
        if not keep_files:
            continue
        destination.mkdir(parents=True, exist_ok=True)
        for plugin in directory.glob("*.dll"):
            if _plugin_stem(plugin.name) in keep_files:
                shutil.copy2(plugin, destination / plugin.name)
                copied += 1
            else:
                skipped += 1
    # Un cache de greffons absent est préférable à un cache vide : libVLC rescanne le dossier.
    stale = target / "plugins" / "plugins.dat"
    if stale.exists():
        stale.unlink()
    log(f"greffons VLC copiés : {copied} (ignorés : {skipped})")


def remove_plugin_cache() -> None:
    """Ne livre pas plugins.dat : le cache généré hors contexte est vide et masque les greffons."""
    cache = DIST_ROOT / APP_NAME / "vlc" / "plugins" / "plugins.dat"
    if cache.exists():
        cache.unlink()
        log("cache de greffons retiré (libVLC rescannera le dossier au démarrage)")


def prune_payload() -> None:
    """Retire les fichiers Qt inutiles à une application Widgets (QML, OpenGL logiciel, traductions)."""
    internal = DIST_ROOT / APP_NAME / "_internal"
    if not internal.exists():
        return
    removed = 0.0
    for relative in (
        "PySide6/opengl32sw.dll",
        "PySide6/Qt6Qml.dll",
        "PySide6/Qt6QmlModels.dll",
        "PySide6/Qt6Quick.dll",
        "PySide6/Qt6QuickWidgets.dll",
        "PySide6/Qt6Pdf.dll",
        "PySide6/Qt6QmlWorkerScript.dll",
    ):
        target = internal / relative
        if target.is_file():
            removed += target.stat().st_size / (1024 * 1024)
            target.unlink()
    for folder in ("PySide6/qml", "PySide6/translations"):
        directory = internal / folder
        if not directory.is_dir():
            continue
        for item in list(directory.rglob("*")):
            if item.is_file() and not item.name.startswith(("qtbase_fr", "qt_fr")):
                removed += item.stat().st_size / (1024 * 1024)
                item.unlink()
    log(f"fichiers Qt superflu retirés : {removed:.1f} Mo")


def directory_size(path: Path) -> float:
    total = sum(file.stat().st_size for file in path.rglob("*") if file.is_file())
    return total / (1024 * 1024)


def main() -> int:
    parser = argparse.ArgumentParser(description="Construit VigieCam.exe")
    parser.add_argument(
        "--thin-plugins",
        action="store_true",
        help="n'embarque qu'un sous-ensemble de greffons VLC (plus léger, rendu non garanti)",
    )
    parser.add_argument("--skip-pyinstaller", action="store_true", help="ne refait que la partie VLC")
    args = parser.parse_args()

    vlc_home = find_vlc()
    log(f"VLC source : {vlc_home}")

    if not args.skip_pyinstaller:
        icon = make_icon()
        version_file = make_version_file()
        run_pyinstaller(icon, version_file)

    app_dir = DIST_ROOT / APP_NAME
    if not (app_dir / f"{APP_NAME}.exe").is_file():
        raise SystemExit(f"Exécutable introuvable dans {app_dir}")
    copy_vlc(vlc_home, full=not args.thin_plugins)
    remove_plugin_cache()
    prune_payload()
    log(f"taille finale : {directory_size(app_dir):.1f} Mo — {app_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
