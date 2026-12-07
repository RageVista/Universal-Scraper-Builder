"""Render the tracked SVG into a multi-resolution Windows ICO for PyInstaller."""
from pathlib import Path
import struct
import sys
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "universal_scraper_builder/assets/app_icon.svg"
SIZES = (16, 24, 32, 48, 64, 128, 256)

def main():
    renderer = QSvgRenderer(str(SOURCE))
    if not renderer.isValid():
        raise ValueError("Invalid application SVG")
    images = []
    for size in SIZES:
        image = QImage(size, size, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        try:
            renderer.render(painter)
        finally:
            painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        if not image.save(buffer, "PNG"):
            raise RuntimeError("Icon PNG encoding failed")
        images.append(bytes(buffer.data()))
    offset = 6 + 16 * len(images)
    entries = []
    for size, payload in zip(SIZES, images):
        dimension = size if size < 256 else 0
        entries.append(struct.pack("<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(payload), offset))
        offset += len(payload)
    output = ROOT / "build/app_icon.ico"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(struct.pack("<HHH", 0, 1, len(images)) + b"".join(entries + images))
    print(output)
    return 0

if __name__ == "__main__":
    sys.exit(main())
