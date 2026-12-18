"""Ikona programu: brązowy kafelek z kartką listy zakupów i zielonym „ptaszkiem” (jak w wersji w claude.ai).

Uruchomione bezpośrednio zapisuje PNG (do budowy ikony .icns):  python -m przepisy_app.icon ikona.png 1024
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap


def icon_pixmap(size: int = 256) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 256, size / 256)

    def rr(x, y, w, h, r):
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, w, h), r, r)
        return path

    p.fillPath(rr(8, 8, 240, 240, 54), QColor("#8a4b1f"))
    p.fillPath(rr(62, 40, 132, 176, 14), QColor("#fffaf3"))
    p.setPen(QPen(QColor("#c9b8a6"), 9, Qt.SolidLine, Qt.RoundCap))
    for y in (92, 128, 164):
        p.drawLine(QPointF(112, y), QPointF(172, y))
    p.setPen(QPen(QColor("#8a4b1f"), 6))
    for y in (92, 128, 164):
        p.drawPath(rr(78, y - 11, 22, 22, 5))
    p.setPen(QPen(QColor("#2e7d32"), 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(80, 91), QPointF(88, 99), QPointF(104, 79)])
    p.end()
    return pm


def app_icon() -> QIcon:
    return QIcon(icon_pixmap(512))


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    out = sys.argv[1] if len(sys.argv) > 1 else "ikona.png"
    size = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
    icon_pixmap(size).save(out)
    print("zapisano", out)
