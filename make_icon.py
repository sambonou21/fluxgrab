"""Generate assets/icon.ico (multi-size, PNG-compressed entries) and icon.png."""
from __future__ import annotations

import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QApplication

SIZES = (16, 24, 32, 48, 64, 128, 256)


def render(size: int) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    s = size / 256.0

    tile = QPainterPath()
    tile.addRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 56 * s, 56 * s)
    grad = QLinearGradient(0, 0, 256 * s, 256 * s)
    grad.setColorAt(0.0, QColor("#0f2233"))
    grad.setColorAt(0.55, QColor("#0a1622"))
    grad.setColorAt(1.0, QColor("#0c2012"))
    p.fillPath(tile, grad)
    p.setPen(QPen(QColor("#2c4a66"), max(1.0, 4 * s)))
    p.drawPath(tile)

    # Play triangle inside a rounded screen frame (video)
    screen = QRectF(46 * s, 42 * s, 164 * s, 108 * s)
    p.setPen(QPen(QColor("#8fb3d6"), max(1.5, 5 * s)))
    p.setBrush(QColor(8, 18, 28, 180))
    p.drawRoundedRect(screen, 16 * s, 16 * s)
    play = QPolygonF([QPointF(110 * s, 68 * s), QPointF(110 * s, 124 * s), QPointF(158 * s, 96 * s)])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#b8ff3c"))
    p.drawPolygon(play)

    # Download arrow (shaft + head) below screen
    pen = QPen(QColor("#b8ff3c"), max(2.0, 16 * s), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.drawLine(QPointF(128 * s, 158 * s), QPointF(128 * s, 206 * s))
    p.drawLine(QPointF(102 * s, 184 * s), QPointF(128 * s, 210 * s))
    p.drawLine(QPointF(154 * s, 184 * s), QPointF(128 * s, 210 * s))
    # Tray
    p.setPen(QPen(QColor("#e8f1fa"), max(2.0, 12 * s), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawLine(QPointF(76 * s, 218 * s), QPointF(180 * s, 218 * s))
    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def main() -> int:
    _app = QApplication(sys.argv)
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    os.makedirs(out_dir, exist_ok=True)
    blobs = [png_bytes(render(size)) for size in SIZES]
    ico = os.path.join(out_dir, "icon.ico")
    header = struct.pack("<HHH", 0, 1, len(SIZES))
    offset = 6 + 16 * len(SIZES)
    entries = b""
    for size, blob in zip(SIZES, blobs):
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    with open(ico, "wb") as handle:
        handle.write(header + entries + b"".join(blobs))
    png_path = os.path.join(out_dir, "icon.png")
    with open(png_path, "wb") as handle:
        handle.write(blobs[-1])
    print("wrote", ico, os.path.getsize(ico), "bytes;", png_path, os.path.getsize(png_path), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
