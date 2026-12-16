"""Installateur / désinstallateur de VigieCam (exécutable unique, installation par utilisateur).

Compilé par ``packaging/make_installer.py`` avec la charge utile ``VigieCam.zip`` embarquée.

    VigieCam-Setup.exe                   → assistant d'installation
    VigieCam-Setup.exe --silent          → installation sans interaction (dossier par défaut)
    VigieCam-Setup.exe --uninstall       → désinstallation
    VigieCam-Setup.exe --target <dossier>  → autre dossier d'installation (tests, autre profil)
    options : --desktop (raccourci Bureau), --autostart (lancement à l'ouverture de session)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "VigieCam"
APP_VERSION = "1.0.0"
EXE_NAME = "VigieCam.exe"
UNINSTALL_NAME = "Desinstaller VigieCam.exe"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\VigieCam"


# ---------------------------------------------------------------------------
# chemins et ressources
# ---------------------------------------------------------------------------
def bundle_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def payload_path() -> Path:
    return bundle_dir() / "payload" / "VigieCam.zip"


def default_install_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / APP_NAME


def app_icon() -> QIcon:
    candidate = bundle_dir() / "vigiecam.ico"
    if candidate.is_file():
        return QIcon(str(candidate))
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.black)
    return QIcon(pixmap)


def desktop_dir() -> Path:
    return Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"


def start_menu_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


# ---------------------------------------------------------------------------
# raccourcis, registre, processus
# ---------------------------------------------------------------------------
def create_shortcut(link: Path, target: Path) -> bool:
    """Crée un raccourci .lnk via WScript.Shell (aucune dépendance externe)."""
    link.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{link}');"
        "$s.TargetPath = '{target}';"
        "$s.WorkingDirectory = '{work}';"
        "$s.IconLocation = '{target},0';"
        "$s.Description = 'VigieCam — visualisation de caméras RTSP';"
        "$s.Save()"
    ).format(
        link=str(link).replace("'", "''"),
        target=str(target).replace("'", "''"),
        work=str(target.parent).replace("'", "''"),
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            check=False,
            capture_output=True,
            timeout=40,
        )
        return link.is_file()
    except (OSError, subprocess.SubprocessError):
        return False


def register_uninstall(install_dir: Path, uninstaller: Path | None = None) -> None:
    import winreg

    exe = uninstaller or (install_dir / UNINSTALL_NAME)
    values: dict[str, object] = {
        "DisplayName": APP_NAME,
        "DisplayVersion": APP_VERSION,
        "Publisher": APP_NAME,
        "DisplayIcon": str(install_dir / EXE_NAME),
        "InstallLocation": str(install_dir),
        "UninstallString": f'"{exe}" --uninstall',
        "NoModify": 1,
        "NoRepair": 1,
    }
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in values.items():
            if isinstance(value, str):
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
            else:
                winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, int(value))


def unregister_uninstall() -> None:
    import winreg

    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except FileNotFoundError:
        pass


def set_autostart(exe: Path, enabled: bool) -> None:
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{exe}" --minimized')
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


def stop_running_app() -> None:
    """Ferme l'application si elle tourne (sinon les fichiers restent verrouillés)."""
    try:
        subprocess.run(
            ["taskkill", "/IM", EXE_NAME, "/F"], capture_output=True, check=False, timeout=20
        )
    except (OSError, subprocess.SubprocessError):
        pass


def write_uninstaller(target: Path) -> Path:
    """Copie l'installateur dans le dossier cible : il devient le désinstallateur."""
    destination = target / UNINSTALL_NAME
    try:
        source = Path(sys.executable)
        if source.is_file() and source.resolve() != destination.resolve():
            shutil.copy2(source, destination)
    except OSError:
        return Path(sys.executable)
    return destination if destination.is_file() else Path(sys.executable)


def perform_install(
    target: Path,
    desktop_shortcut: bool = False,
    autostart: bool = False,
    make_uninstaller: bool = True,
    report: Callable[[int, str], None] | None = None,
) -> None:
    """Installe VigieCam dans ``target`` (assistant et mode silencieux partagent ce code)."""

    def step(percent: int, message: str) -> None:
        if report is not None:
            report(percent, message)

    archive = payload_path()
    if not archive.is_file():
        raise RuntimeError("La charge utile est absente de l'installateur.")

    stop_running_app()
    step(3, "Préparation du dossier…")
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)

    step(8, "Extraction des fichiers (environ 220 Mo)…")
    with zipfile.ZipFile(archive) as bundle:
        members = [info for info in bundle.infolist() if not info.is_dir()]
        total = max(1, len(members))
        for index, info in enumerate(members):
            bundle.extract(info, target)
            if index % 20 == 0:
                step(8 + int(78 * index / total), "Extraction des fichiers…")

    exe = target / EXE_NAME
    if not exe.is_file():
        raise RuntimeError("L'archive ne contient pas VigieCam.exe.")

    step(88, "Création des raccourcis…")
    create_shortcut(start_menu_dir() / f"{APP_NAME}.lnk", exe)
    desktop_link = desktop_dir() / f"{APP_NAME}.lnk"
    if desktop_shortcut:
        create_shortcut(desktop_link, exe)
    else:
        desktop_link.unlink(missing_ok=True)

    if make_uninstaller:
        step(93, "Enregistrement de la désinstallation…")
        register_uninstall(target, write_uninstaller(target))
    else:
        unregister_uninstall()

    set_autostart(exe, autostart)
    step(100, "Installation terminée.")


# ---------------------------------------------------------------------------
# installation (thread séparé pour garder l'interface réactive)
# ---------------------------------------------------------------------------
class InstallWorker(QThread):
    progress = Signal(int, str)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(
        self,
        target: Path,
        archive: Path,
        desktop_shortcut: bool,
        autostart: bool,
        make_uninstaller: bool = True,
    ) -> None:
        super().__init__()
        self._target = target
        self._archive = archive
        self._desktop = desktop_shortcut
        self._autostart = autostart
        self._make_uninstaller = make_uninstaller

    def run(self) -> None:
        try:
            perform_install(
                self._target,
                desktop_shortcut=self._desktop,
                autostart=self._autostart,
                make_uninstaller=self._make_uninstaller,
                report=lambda percent, message: self.progress.emit(percent, message),
            )
        except Exception as exc:  # noqa: BLE001 - message présenté à l'utilisateur
            self.failed.emit(str(exc))
        else:
            self.finished_ok.emit()


# ---------------------------------------------------------------------------
# interface
# ---------------------------------------------------------------------------
class SetupDialog(QDialog):
    def __init__(self, target: Path | None = None) -> None:
        super().__init__()
        self._worker: InstallWorker | None = None
        self._target = target or default_install_dir()

        self.setWindowTitle(f"Installation de {APP_NAME} {APP_VERSION}")
        self.setWindowIcon(app_icon())
        self.setFixedSize(620, 450)
        self.setStyleSheet(self._stylesheet())

        self._stack = QStackedWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)
        self._stack.addWidget(self._build_install_page())
        self._stack.addWidget(self._build_done_page())

    def _stylesheet(self) -> str:
        return """
        QDialog { background: #0a0d13; }
        QLabel { color: #e8ecf4; font-family: 'Segoe UI'; font-size: 9.5pt; }
        QLabel#Title { font-size: 16pt; font-weight: 600; }
        QLabel#Sub { color: #8b95a7; font-size: 9pt; }
        QLabel#Hint { color: #8b95a7; font-size: 8.5pt; }
        QLineEdit { background: #151b26; border: 1px solid #2f3949; border-radius: 7px;
                    padding: 6px 8px; color: #e8ecf4; }
        QCheckBox { color: #e8ecf4; spacing: 8px; font-family: 'Segoe UI'; font-size: 9.5pt; }
        QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #2f3949;
                               border-radius: 4px; background: #151b26; }
        QCheckBox::indicator:checked { background: #4f8cff; border-color: #4f8cff; }
        QPushButton { background: #1a2130; border: 1px solid #2f3949; border-radius: 7px;
                      padding: 8px 16px; color: #e8ecf4; font-family: 'Segoe UI'; }
        QPushButton:hover { background: #242c3a; }
        QPushButton:disabled { color: #8b95a7; }
        QPushButton[variant="primary"] { background: #4f8cff; border-color: #4f8cff;
                                         color: white; font-weight: 600; }
        QPushButton[variant="primary"]:hover { background: #6ba0ff; }
        QProgressBar { border: none; border-radius: 4px; background: #151b26; height: 8px;
                       text-align: center; color: transparent; }
        QProgressBar::chunk { background: #4f8cff; border-radius: 4px; }
        """

    # ----- pages ---------------------------------------------------------
    def _build_install_page(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)
        logo = QLabel(page)
        logo.setPixmap(app_icon().pixmap(48, 48))
        logo.setFixedSize(52, 52)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel(APP_NAME, page)
        title.setObjectName("Title")
        subtitle = QLabel("Visualisation de caméras RTSP — version " + APP_VERSION, page)
        subtitle.setObjectName("Sub")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addWidget(logo)
        header.addLayout(titles)
        header.addStretch(1)
        layout.addLayout(header)

        layout.addWidget(QLabel("Dossier d'installation", page))
        folder_row = QHBoxLayout()
        self._folder = QLineEdit(str(self._target), page)
        self._folder.setReadOnly(True)
        change = QPushButton("Changer…", page)
        change.clicked.connect(self._choose_folder)
        folder_row.addWidget(self._folder, 1)
        folder_row.addWidget(change)
        layout.addLayout(folder_row)

        hint = QLabel(
            "Installation pour ton compte Windows uniquement : aucun droit administrateur requis. "
            "L'application occupe environ 220 Mo (moteur vidéo VLC inclus).",
            page,
        )
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self._desktop = QCheckBox("Créer un raccourci sur le Bureau", page)
        self._desktop.setChecked(True)
        self._autostart = QCheckBox("Lancer VigieCam à l'ouverture de session", page)
        layout.addWidget(self._desktop)
        layout.addWidget(self._autostart)

        self._status = QLabel("Prêt à installer.", page)
        self._status.setObjectName("Hint")
        self._progress = QProgressBar(page)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        layout.addWidget(self._status)
        layout.addWidget(self._progress)
        layout.addStretch(1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self._cancel = QPushButton("Annuler", page)
        self._cancel.clicked.connect(self.reject)
        self._install = QPushButton("Installer", page)
        self._install.setProperty("variant", "primary")
        self._install.setDefault(True)
        self._install.clicked.connect(self._start_install)
        buttons.addWidget(self._cancel)
        buttons.addWidget(self._install)
        layout.addLayout(buttons)
        return page

    def _build_done_page(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 26, 26, 22)
        layout.setSpacing(12)

        title = QLabel(f"{APP_NAME} est installé", page)
        title.setObjectName("Title")
        self._done_text = QLabel("", page)
        self._done_text.setWordWrap(True)
        hint = QLabel(
            "La configuration et les mots de passe sont enregistrés dans %APPDATA%\\VigieCam : "
            "ils sont conservés lors d'une mise à jour ou d'une désinstallation.",
            page,
        )
        hint.setObjectName("Hint")
        hint.setWordWrap(True)

        self._launch = QCheckBox("Lancer VigieCam maintenant", page)
        self._launch.setChecked(True)

        layout.addWidget(title)
        layout.addWidget(self._done_text)
        layout.addWidget(hint)
        layout.addStretch(1)
        layout.addWidget(self._launch)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        finish = QPushButton("Terminer", page)
        finish.setProperty("variant", "primary")
        finish.setDefault(True)
        finish.clicked.connect(self._finish)
        buttons.addWidget(finish)
        layout.addLayout(buttons)
        return page

    # ----- actions -------------------------------------------------------
    def _choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Dossier d'installation", str(self._target))
        if chosen:
            self._target = Path(chosen) / APP_NAME
            self._folder.setText(str(self._target))

    def _start_install(self) -> None:
        archive = payload_path()
        if not archive.is_file():
            QMessageBox.critical(
                self,
                "Installation impossible",
                "La charge utile de l'installateur est absente.\n"
                "Retélécharge VigieCam-Setup.exe depuis le dossier dist/.",
            )
            return
        if self._target.exists() and any(self._target.iterdir()):
            answer = QMessageBox.question(
                self,
                "Mise à jour",
                f"Le dossier\n{self._target}\nexiste déjà.\n\nRemplacer l'installation existante ?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self._install.setEnabled(False)
        self._cancel.setEnabled(False)
        self._progress.setValue(0)
        self._status.setText("Installation en cours…")

        self._worker = InstallWorker(
            self._target, archive, self._desktop.isChecked(), self._autostart.isChecked()
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.start()

    def _on_progress(self, percent: int, message: str) -> None:
        self._progress.setValue(percent)
        self._status.setText(message)

    def _on_success(self) -> None:
        self._done_text.setText(
            f"Les fichiers sont dans :\n{self._target}\n\n"
            "Un raccourci a été ajouté au menu Démarrer"
            + (" et sur le Bureau" if self._desktop.isChecked() else "")
            + ". La désinstallation se fait depuis Paramètres → Applications."
        )
        self._stack.setCurrentIndex(1)

    def _on_failure(self, message: str) -> None:
        self._install.setEnabled(True)
        self._cancel.setEnabled(True)
        self._progress.setValue(0)
        self._status.setText("Échec de l'installation.")
        QMessageBox.critical(self, "Installation impossible", message)

    def _finish(self) -> None:
        if self._launch.isChecked():
            exe = self._target / EXE_NAME
            if exe.is_file():
                try:
                    subprocess.Popen([str(exe)], cwd=str(self._target))
                except OSError:
                    pass
        self.accept()

    def closeEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._worker is not None and self._worker.isRunning():
            event.ignore()
            return
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# désinstallation
# ---------------------------------------------------------------------------
def uninstall(interactive: bool = True) -> int:
    import winreg

    install_dir = default_install_dir()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            install_dir = Path(winreg.QueryValueEx(key, "InstallLocation")[0])
    except OSError:
        pass

    if interactive:
        QApplication.instance() or QApplication(sys.argv[:1])
        answer = QMessageBox.question(
            None,
            "Désinstaller VigieCam",
            f"Supprimer VigieCam de :\n{install_dir} ?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return 0
        if QMessageBox.question(
            None,
            "Configuration",
            "Supprimer aussi la configuration et la liste des caméras ?\n\n"
            "« Non » conserve tes caméras pour une réinstallation ultérieure.",
        ) == QMessageBox.StandardButton.Yes:
            appdata = os.environ.get("APPDATA")
            if appdata:
                shutil.rmtree(Path(appdata) / APP_NAME, ignore_errors=True)

    stop_running_app()
    set_autostart(install_dir / EXE_NAME, False)
    for link in (start_menu_dir() / f"{APP_NAME}.lnk", desktop_dir() / f"{APP_NAME}.lnk"):
        link.unlink(missing_ok=True)
    unregister_uninstall()

    if install_dir.exists():
        for item in install_dir.iterdir():
            if item.name == UNINSTALL_NAME:
                continue
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
            else:
                item.unlink(missing_ok=True)
        leftover = install_dir / UNINSTALL_NAME
        if leftover.exists():
            subprocess.Popen(
                [
                    "cmd", "/c", "ping", "127.0.0.1", "-n", "3", ">nul",
                    "&", "del", "/f", "/q", str(leftover),
                    "&", "rmdir", str(install_dir),
                ]
            )

    if interactive:
        QMessageBox.information(None, "Désinstallation terminée", "VigieCam a été désinstallé.")
    return 0


# ---------------------------------------------------------------------------
# point d'entrée
# ---------------------------------------------------------------------------
def main() -> int:
    arguments = sys.argv[1:]

    target_override: Path | None = None
    if "--target" in arguments:
        try:
            target_override = Path(arguments[arguments.index("--target") + 1])
        except IndexError:
            raise SystemExit("--target attend un dossier")

    if "--uninstall" in arguments:
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
        QApplication(sys.argv[:1])
        return uninstall(interactive="--silent" not in arguments)

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(app_icon())
    app.setStyle("Fusion")

    if "--silent" in arguments:
        perform_install(
            target_override or default_install_dir(),
            desktop_shortcut="--desktop" in arguments,
            autostart="--autostart" in arguments,
        )
        return 0

    dialog = SetupDialog(target_override)
    dialog.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
