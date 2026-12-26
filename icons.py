from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _canvas(size: int = 24) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(size * 2, size * 2)  # 2x for crisp HiDPI
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return pm, p


def make_speaker_icon(color: str = "#E0F2FE", playing: bool = False) -> QIcon:
    pm, p = _canvas(24)
    pen = QPen(QColor(color), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    # Speaker cone
    path = QPainterPath()
    path.moveTo(5.0, 9.5)
    path.lineTo(8.5, 9.5)
    path.lineTo(13.0, 5.5)
    path.lineTo(13.0, 18.5)
    path.lineTo(8.5, 14.5)
    path.lineTo(5.0, 14.5)
    path.closeSubpath()
    p.drawPath(path)

    # Sound waves
    p.drawArc(QRectF(13.2, 8.5, 4.5, 7.0), -50 * 16, 100 * 16)
    if playing:
        wave_pen = QPen(QColor("#38BDF8"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(wave_pen)
    p.drawArc(QRectF(14.5, 6.0, 7.0, 12.0), -50 * 16, 100 * 16)

    p.end()
    return QIcon(pm)


def make_settings_icon(color: str = "#CBD5E1") -> QIcon:
    """Crisp Lucide-style sliders/settings icon."""
    pm, p = _canvas(20)
    pen = QPen(QColor(color), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(QColor("#0F172A"))

    # 3 horizontal slider lines with knobs
    rows = [(6.0, 13.0), (10.0, 7.0), (14.0, 12.0)]
    for y, knob_x in rows:
        p.drawLine(QPointF(4.0, y), QPointF(16.0, y))
        p.drawEllipse(QPointF(knob_x, y), 1.8, 1.8)

    p.end()
    return QIcon(pm)


def make_chevron_icon(color: str = "#CBD5E1", direction: str = "up") -> QIcon:
    pm, p = _canvas(20)
    pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)

    path = QPainterPath()
    if direction == "up":
        path.moveTo(5.5, 12.5)
        path.lineTo(10.0, 7.5)
        path.lineTo(14.5, 12.5)
    else:
        path.moveTo(5.5, 7.5)
        path.lineTo(10.0, 12.5)
        path.lineTo(14.5, 7.5)
    p.drawPath(path)

    p.end()
    return QIcon(pm)


def make_close_icon(color: str = "#CBD5E1") -> QIcon:
    pm, p = _canvas(20)
    pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(6.0, 6.0), QPointF(14.0, 14.0))
    p.drawLine(QPointF(14.0, 6.0), QPointF(6.0, 14.0))
    p.end()
    return QIcon(pm)
