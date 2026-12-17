"""Assemble le pack livrable : application, installateur .exe et archive portable.

    python packaging/make_installer.py                  # tout
    python packaging/make_installer.py --rebuild-payload  # force la réarchive de l'application
    python packaging/make_installer.py --no-setup         # sans l'installateur .exe

Prérequis : ``python packaging/build.py`` (dossier ``dist/VigieCam``).
Produit dans ``dist/`` :

    VigieCam-Setup.exe         installateur unique (assistant, ~140 Mo)
    VigieCam/                  application prête à l'emploi (portable)
    Installer-VigieCam.cmd     installation par script (secours si l'exe est bloqué)
    install.ps1 / uninstall.ps1
    VigieCam-portable.zip      archive à décompresser où l'on veut
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP_DIR = DIST / "VigieCam"
INSTALLER_SRC = ROOT / "installer"
PAYLOAD_DIR = ROOT / "build" / "payload"
PAYLOAD = PAYLOAD_DIR / "VigieCam.zip"
ICON = ROOT / "build" / "resources" / "vigiecam.ico"
APP_NAME = "VigieCam"
VERSION = "1.1.0"


def log(message: str) -> None:
    print(f"[pack] {message}", flush=True)


def check_app() -> None:
    if not (APP_DIR / "VigieCam.exe").is_file():
        raise SystemExit("dist/VigieCam/VigieCam.exe absent : lance d'abord « python packaging/build.py ».")
    if not (APP_DIR / "vlc" / "libvlc.dll").is_file():
        raise SystemExit("Moteur VLC absent de dist/VigieCam/vlc : relance packaging/build.py.")


def copy_installer() -> None:
    for name in ("Installer-VigieCam.cmd", "install.ps1", "uninstall.ps1"):
        shutil.copy2(INSTALLER_SRC / name, DIST / name)
    log("installateur par script copié dans dist/")


def make_portable() -> None:
    target = DIST / "VigieCam-portable.zip"
    if target.exists():
        target.unlink()
    log("compression de l'archive portable…")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(APP_DIR.rglob("*")):
            if path.is_file():
                archive.write(path, Path("VigieCam") / path.relative_to(APP_DIR))
    log(f"portable : {target.name} ({target.stat().st_size / 1024 / 1024:.1f} Mo)")


def make_payload(force: bool = False) -> None:
    """Archive de l'application embarquée dans l'installateur (stockée, l'exe la compresse)."""
    if PAYLOAD.exists() and not force:
        if PAYLOAD.stat().st_mtime >= APP_DIR.joinpath("VigieCam.exe").stat().st_mtime:
            log(f"charge utile déjà à jour ({PAYLOAD.stat().st_size / 1024 / 1024:.1f} Mo)")
            return
    PAYLOAD_DIR.mkdir(parents=True, exist_ok=True)
    PAYLOAD.unlink(missing_ok=True)
    log("archivage de l'application pour l'installateur…")
    with zipfile.ZipFile(PAYLOAD, "w", zipfile.ZIP_STORED) as archive:
        for path in sorted(APP_DIR.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(APP_DIR))
    log(f"charge utile : {PAYLOAD.stat().st_size / 1024 / 1024:.1f} Mo")


def version_file() -> Path:
    target = ROOT / "build" / "resources" / "version_setup.txt"
    numbers = tuple(int(part) for part in VERSION.split(".")) + (0,)
    target.write_text(
        "VSVersionInfo(\n"
        f"  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0,\n"
        "                  OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        "  kids=[\n"
        "    StringFileInfo([StringTable('040C04B0', [\n"
        f"      StringStruct('CompanyName', '{APP_NAME}'),\n"
        "      StringStruct('FileDescription', 'Installateur VigieCam'),\n"
        f"      StringStruct('FileVersion', '{VERSION}'),\n"
        "      StringStruct('InternalName', 'VigieCam-Setup'),\n"
        "      StringStruct('LegalCopyright', 'Licence MIT'),\n"
        "      StringStruct('OriginalFilename', 'VigieCam-Setup.exe'),\n"
        f"      StringStruct('ProductName', '{APP_NAME}'),\n"
        f"      StringStruct('ProductVersion', '{VERSION}')])]),\n"
        "    VarFileInfo([VarStruct('Translation', [1036, 1200])])\n"
        "  ]\n"
        ")\n",
        encoding="utf-8",
    )
    return target


def build_setup() -> None:
    if not ICON.is_file():
        raise SystemExit("Icône absente : relance packaging/build.py.")
    if not PAYLOAD.is_file():
        raise SystemExit("Charge utile absente : relance sans --no-setup.")
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", f"{APP_NAME}-Setup",
        "--distpath", str(DIST),
        "--workpath", str(ROOT / "build" / "pyinstaller-setup"),
        "--specpath", str(ROOT / "build"),
        "--icon", str(ICON),
        "--version-file", str(version_file()),
        "--add-data", f"{PAYLOAD};payload",
        "--add-data", f"{ICON};.",
        "--exclude-module", "PySide6.QtQuick",
        "--exclude-module", "PySide6.QtQml",
        "--exclude-module", "PySide6.QtMultimedia",
        "--exclude-module", "PySide6.QtNetwork",
        "--exclude-module", "PySide6.QtWebEngineCore",
        "--exclude-module", "PySide6.QtWebEngineWidgets",
        "--exclude-module", "PySide6.QtPdf",
        "--exclude-module", "tkinter",
        str(ROOT / "packaging" / "setup_app.py"),
    ]
    log("compilation de l'installateur (PyInstaller, quelques minutes)…")
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode != 0:
        raise SystemExit(f"PyInstaller a échoué (code {result.returncode}).")
    setup = DIST / f"{APP_NAME}-Setup.exe"
    if not setup.is_file():
        raise SystemExit("Installateur non généré.")
    log(f"installateur : {setup.name} ({setup.stat().st_size / 1024 / 1024:.0f} Mo)")


def main() -> int:
    check_app()
    copy_installer()
    if "--no-zip" not in sys.argv:
        make_portable()
    if "--no-setup" not in sys.argv:
        make_payload(force="--rebuild-payload" in sys.argv)
        build_setup()

    size = sum(item.stat().st_size for item in APP_DIR.rglob("*") if item.is_file()) / 1024 / 1024
    log(f"application : dist/VigieCam ({size:.0f} Mo)")
    log("installation : double-clic sur dist/VigieCam-Setup.exe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
