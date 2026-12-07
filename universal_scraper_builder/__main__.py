import logging
import os
import sqlite3
import sys
from pathlib import Path
from .version import version_line
from .core.app_data import default_data_directory,explicit_directory,legacy_candidates,has_data,snapshot_data


def configure_browser_mode(argv):
    """Opt-in software rendering before Qt imports; preserve other browser flags."""
    args = list(argv)
    if "--browser-software" in args[1:]:
        args = [args[0]] + [arg for arg in args[1:] if arg != "--browser-software"]
        flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
        if "--disable-gpu" not in flags.split():
            os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (flags + " --disable-gpu").strip()
    return args


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    if argv[1:] == ['--version']:
        print(version_line())
        return 0
    argv = configure_browser_mode(argv)
    override=None
    if len(argv)>1 and argv[1]=='--data-dir':
        if len(argv)!=3:
            print('Usage: --data-dir ABSOLUTE_PATH',file=sys.stderr)
            return 2
        try:
            override=explicit_directory(argv[2])
        except ValueError as exc:
            print(str(exc),file=sys.stderr)
            return 2
        argv=argv[:1]
    from PySide6.QtWidgets import QApplication,QMessageBox,QInputDialog,QFileDialog
    from PySide6.QtCore import QStandardPaths
    from .gui.main_window import MainWindow
    from PySide6.QtGui import QIcon
    app = QApplication(argv)
    icon = QIcon(str(Path(__file__).with_name('assets') / 'app_icon.svg'))
    app.setWindowIcon(icon)
    legacy=Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
    try:
        directory=override or default_data_directory(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation))
        if override is None and not directory.exists():
            candidates=legacy_candidates(directory,legacy)
            if candidates:
                choices=[str(p) for p in candidates]+["Choose another existing data folder","Start fresh (leave old data unchanged)"]
                choice,ok=QInputDialog.getItem(None,"Existing application data",
                    "Close all older application instances before copying. Choose one data folder to copy; folders are never merged.",choices,0,False)
                if not ok:
                    return 0
                if choice=="Choose another existing data folder":
                    choice=QFileDialog.getExistingDirectory(None,"Select existing application data directory")
                    if not choice:
                        return 0
                if choice!="Start fresh (leave old data unchanged)":
                    snapshot_data(Path(choice),directory)
        directory.mkdir(parents=True,exist_ok=True)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        QMessageBox.critical(None,"Application data error",str(exc))
        return 1
    logging.basicConfig(filename=directory / "scraper_builder.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.info('Starting %s', version_line())
    logging.info('Runtime frozen=%s; browser GPU disabled=%s', getattr(sys, 'frozen', False), '--disable-gpu' in os.environ.get('QTWEBENGINE_CHROMIUM_FLAGS', '').split())
    window = MainWindow(directory / "sites.sqlite3")
    window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
