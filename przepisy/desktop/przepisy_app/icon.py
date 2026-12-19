"""Ikona programu: uśmiechnięta buźka w czapce kucharskiej z łyżką i widelcem, bez tła.

Uruchomione bezpośrednio zapisuje PNG (do budowy ikony .icns):  python -m przepisy_app.icon ikona.png 1024
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QGuiApplication, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)


def _rr(x, y, w, h, r) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


def _lin(x1, y1, x2, y2, *stops) -> QBrush:
    g = QLinearGradient(x1, y1, x2, y2)
    for i, c in enumerate(stops):
        g.setColorAt(i / (len(stops) - 1), QColor(c))
    return QBrush(g)


def _face(p: QPainter) -> None:
    g = QRadialGradient(QPointF(110, 128), 96)
    g.setColorAt(0, QColor("#ffe98a"))
    g.setColorAt(0.65, QColor("#ffcb2e"))
    g.setColorAt(1, QColor("#f29d16"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(128, 152), 74, 74)
    # brwi
    p.setPen(QPen(QColor("#6b3a17"), 7, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(86, 112, 34, 18), 30 * 16, 120 * 16)
    p.drawArc(QRectF(136, 112, 34, 18), 30 * 16, 120 * 16)
    # oczy
    for cx in (103, 153):
        eg = QRadialGradient(QPointF(cx, 150), 20)
        eg.setColorAt(0, QColor("#4f8fe0"))
        eg.setColorAt(1, QColor("#0f2a5c"))
        p.setPen(QPen(QColor("#3b2a1a"), 3))
        p.setBrush(QBrush(eg))
        p.drawEllipse(QPointF(cx, 146), 15, 18)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(cx - 4, 139), 6, 6)
        p.drawEllipse(QPointF(cx + 6, 153), 2.5, 2.5)
    # otwarty uśmiech
    mouth = QPainterPath()
    mouth.moveTo(94, 176)
    mouth.quadTo(128, 186, 162, 176)
    mouth.quadTo(156, 216, 128, 216)
    mouth.quadTo(100, 216, 94, 176)
    p.setPen(QPen(QColor("#8a3a12"), 2.5))
    p.setBrush(_lin(0, 176, 0, 216, "#4a140a", "#7a2410"))
    p.drawPath(mouth)


def _hat(p: QPainter) -> None:
    p.setPen(QPen(QColor("#c9d3dc"), 3))
    p.setBrush(_lin(0, 12, 0, 86, "#ffffff", "#e8eef3", "#cfd9e2"))
    p.drawEllipse(QRectF(60, 12, 136, 74))
    p.setBrush(_lin(0, 64, 0, 112, "#ffffff", "#dde5ec"))
    p.drawPath(_rr(78, 62, 100, 46, 10))


def _spoon(p: QPainter) -> None:
    p.save()
    p.translate(62, 206)
    p.rotate(-13)
    p.setPen(Qt.NoPen)
    p.setBrush(_lin(-7, 0, 7, 0, "#8d96a0", "#eef2f5", "#9aa3ad"))
    p.drawPath(_rr(-6, -100, 12, 120, 6))
    p.setPen(QPen(QColor("#6f7882"), 2))
    p.setBrush(_lin(-24, -160, 24, -100, "#7c858f", "#f4f7f9", "#a7b0b9"))
    p.drawEllipse(QPointF(0, -124), 22, 33)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 170))
    p.drawEllipse(QPointF(-8, -134), 5, 12)
    p.restore()


def _fork(p: QPainter) -> None:
    p.save()
    p.translate(194, 206)
    p.rotate(13)
    p.setPen(Qt.NoPen)
    p.setBrush(_lin(-7, 0, 7, 0, "#8d96a0", "#eef2f5", "#9aa3ad"))
    p.drawPath(_rr(-6, -96, 12, 116, 6))
    head = QPainterPath()
    head.moveTo(-22, -128)
    head.lineTo(22, -128)
    head.quadTo(22, -98, 0, -90)
    head.quadTo(-22, -98, -22, -128)
    p.setPen(QPen(QColor("#6f7882"), 2))
    p.setBrush(_lin(-22, 0, 22, 0, "#7b848e", "#f4f7f9", "#a7b0b9"))
    p.drawPath(head)
    for x in (-18, -6, 6, 18):
        p.drawPath(_rr(x - 3.5, -166, 7, 44, 3.5))
    p.restore()


def _fist(p: QPainter, cx: float, cy: float, flip: bool) -> None:
    p.save()
    p.translate(cx, cy)
    if flip:
        p.scale(-1, 1)
    p.setPen(QPen(QColor("#d9861a"), 2.5))
    p.setBrush(_lin(-22, -26, 22, 26, "#ffd25a", "#f6a522"))
    p.drawPath(_rr(-17, -21, 34, 42, 13))
    p.setPen(QPen(QColor("#d9861a"), 3, Qt.SolidLine, Qt.RoundCap))
    for y in (-8, 2, 12):
        p.drawLine(QPointF(0, y), QPointF(14, y))
    p.restore()


def icon_pixmap(size: int = 256) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 256, size / 256)
    _face(p)
    _hat(p)
    _spoon(p)
    _fork(p)
    _fist(p, 62, 204, False)
    _fist(p, 194, 204, True)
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
