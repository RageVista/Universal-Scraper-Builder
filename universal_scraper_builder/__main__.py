import logging
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QStandardPaths
from .gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    directory = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
    directory.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=directory / "scraper_builder.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    window = MainWindow(directory / "sites.sqlite3")
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
