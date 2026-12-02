import logging
import sys
from pathlib import Path
from .version import version_line


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    if argv[1:] == ['--version']:
        print(version_line())
        return 0
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QStandardPaths
    from .gui.main_window import MainWindow
    app = QApplication(argv)
    directory = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
    directory.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=directory / "scraper_builder.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.info('Starting %s', version_line())
    window = MainWindow(directory / "sites.sqlite3")
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
