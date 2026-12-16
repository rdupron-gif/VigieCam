"""Icônes vectorielles dessinées à la volée (aucune dépendance à un jeu d'icônes)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from . import theme

_SCALE = 4  # suréchantillonnage pour un rendu net en HiDPI
_cache: dict[tuple[str, str, int], QIcon] = {}


def _pen(painter: QPainter, color: QColor, width: float = 1.9) -> None:
    pen = QPen(color)
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)


def _polyline(painter: QPainter, points: list[tuple[float, float]]) -> None:
    path = QPainterPath(QPointF(*points[0]))
    for x, y in points[1:]:
        path.lineTo(x, y)
    painter.drawPath(path)


def _plus(p: QPainter, c: QColor) -> None:
    _pen(p, c)
    p.drawLine(QPointF(12, 5), QPointF(12, 19))
    p.drawLine(QPointF(5, 12), QPointF(19, 12))


def _chevron(p: QPainter, c: QColor, direction: str) -> None:
    _pen(p, c)
    if direction == "left":
        _polyline(p, [(14.5, 5.5), (8.5, 12), (14.5, 18.5)])
    elif direction == "right":
        _polyline(p, [(9.5, 5.5), (15.5, 12), (9.5, 18.5)])
    elif direction == "up":
        _polyline(p, [(5.5, 14.5), (12, 8.5), (18.5, 14.5)])
    else:
        _polyline(p, [(5.5, 9.5), (12, 15.5), (18.5, 9.5)])


def _sliders(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.8)
    for y, knob in ((7.0, 9.0), (12.0, 15.0), (17.0, 7.0)):
        p.drawLine(QPointF(4, y), QPointF(20, y))
        p.setBrush(c)
        p.drawEllipse(QPointF(knob, y), 2.1, 2.1)
        p.setBrush(Qt.BrushStyle.NoBrush)


def _grid(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.7)
    for x, y in ((4.5, 4.5), (13.0, 4.5), (4.5, 13.0), (13.0, 13.0)):
        p.drawRoundedRect(QRectF(x, y, 6.5, 6.5), 1.6, 1.6)


def _list(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.8)
    for y in (6.5, 12.0, 17.5):
        p.drawPoint(QPointF(5.5, y))
        p.drawLine(QPointF(10, y), QPointF(19.5, y))
    p.setBrush(c)
    for y in (6.5, 12.0, 17.5):
        p.drawEllipse(QPointF(5.5, y), 1.4, 1.4)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _expand(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.9)
    for x1, y1, x2, y2 in (
        (4.5, 9.5, 4.5, 4.5), (4.5, 4.5, 9.5, 4.5),
        (14.5, 4.5, 19.5, 4.5), (19.5, 4.5, 19.5, 9.5),
        (19.5, 14.5, 19.5, 19.5), (19.5, 19.5, 14.5, 19.5),
        (9.5, 19.5, 4.5, 19.5), (4.5, 19.5, 4.5, 14.5),
    ):
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _collapse(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.9)
    for x1, y1, x2, y2 in (
        (4.5, 9.5, 9.5, 9.5), (9.5, 9.5, 9.5, 4.5),
        (14.5, 4.5, 14.5, 9.5), (14.5, 9.5, 19.5, 9.5),
        (19.5, 14.5, 14.5, 14.5), (14.5, 14.5, 14.5, 19.5),
        (9.5, 19.5, 9.5, 14.5), (9.5, 14.5, 4.5, 14.5),
    ):
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _mic(p: QPainter, c: QColor, muted: bool = False) -> None:
    _pen(p, c, 1.8)
    p.drawRoundedRect(QRectF(9.2, 3.0, 5.6, 10.0), 2.8, 2.8)
    path = QPainterPath(QPointF(6.0, 11.5))
    path.arcTo(QRectF(6.0, 6.5, 12.0, 10.0), 180, 180)
    p.drawPath(path)
    p.drawLine(QPointF(12, 16.5), QPointF(12, 20.5))
    p.drawLine(QPointF(8.5, 20.5), QPointF(15.5, 20.5))
    if muted:
        _pen(p, c, 2.0)
        p.drawLine(QPointF(4.5, 4.5), QPointF(19.5, 19.5))


def _snapshot(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.7)
    p.drawRoundedRect(QRectF(3.0, 7.5, 18.0, 12.5), 2.4, 2.4)
    _polyline(p, [(9.0, 7.5), (10.4, 4.6), (13.6, 4.6), (15.0, 7.5)])
    p.drawEllipse(QPointF(12, 13.7), 3.5, 3.5)


def _refresh(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.9)
    p.drawArc(QRectF(4.2, 4.2, 15.6, 15.6), 60 * 16, 285 * 16)
    arrow = QPainterPath(QPointF(12.2, 2.6))
    arrow.lineTo(15.6, 6.2)
    arrow.lineTo(11.4, 8.0)
    p.setBrush(c)
    p.drawPath(arrow)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _trash(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.7)
    p.drawLine(QPointF(4.5, 6.5), QPointF(19.5, 6.5))
    _polyline(p, [(9.5, 6.5), (9.5, 4.0), (14.5, 4.0), (14.5, 6.5)])
    _polyline(p, [(6.5, 6.5), (7.5, 20.0), (16.5, 20.0), (17.5, 6.5)])
    p.drawLine(QPointF(10.5, 10.0), QPointF(10.9, 16.5))
    p.drawLine(QPointF(13.5, 10.0), QPointF(13.1, 16.5))


def _edit(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.7)
    p.drawRoundedRect(QRectF(4.0, 16.5, 3.5, 3.5), 0.8, 0.8)
    _polyline(p, [(6.0, 17.8), (17.5, 6.3)])
    _polyline(p, [(15.0, 4.0), (20.0, 9.0), (17.5, 6.3), (14.6, 6.8)])


def _download(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.8)
    p.drawLine(QPointF(12, 3.5), QPointF(12, 14.0))
    _polyline(p, [(8.0, 10.2), (12, 14.2), (16.0, 10.2)])
    _polyline(p, [(4.5, 15.5), (4.5, 20.0), (19.5, 20.0), (19.5, 15.5)])


def _upload(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.8)
    p.drawLine(QPointF(12, 14.5), QPointF(12, 4.0))
    _polyline(p, [(8.0, 7.8), (12, 3.8), (16.0, 7.8)])
    _polyline(p, [(4.5, 15.5), (4.5, 20.0), (19.5, 20.0), (19.5, 15.5)])


def _play(p: QPainter, c: QColor) -> None:
    path = QPainterPath(QPointF(7.5, 4.5))
    path.lineTo(19.0, 12.0)
    path.lineTo(7.5, 19.5)
    path.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawPath(path)


def _pause(p: QPainter, c: QColor) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawRoundedRect(QRectF(7.0, 5.0, 3.6, 14.0), 1.2, 1.2)
    p.drawRoundedRect(QRectF(13.4, 5.0, 3.6, 14.0), 1.2, 1.2)


def _close(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.9)
    p.drawLine(QPointF(6.0, 6.0), QPointF(18.0, 18.0))
    p.drawLine(QPointF(18.0, 6.0), QPointF(6.0, 18.0))


def _pin(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.8)
    path = QPainterPath(QPointF(9.0, 4.0))
    for x, y in ((15.0, 4.0), (15.0, 8.5), (17.5, 13.0), (6.5, 13.0), (9.0, 8.5)):
        path.lineTo(x, y)
    path.closeSubpath()
    p.drawPath(path)
    p.drawLine(QPointF(12, 13.0), QPointF(12, 20.5))


def _eye(p: QPainter, c: QColor, hidden: bool = False) -> None:
    _pen(p, c, 1.7)
    path = QPainterPath(QPointF(3.0, 12.0))
    path.quadTo(12.0, 3.0, 21.0, 12.0)
    path.quadTo(12.0, 21.0, 3.0, 12.0)
    p.drawPath(path)
    p.drawEllipse(QPointF(12, 12), 3.0, 3.0)
    if hidden:
        _pen(p, c, 1.9)
        p.drawLine(QPointF(4.0, 20.0), QPointF(20.0, 4.0))


def _check(p: QPainter, c: QColor) -> None:
    _pen(p, c, 2.1)
    _polyline(p, [(5.0, 12.5), (10.0, 17.5), (19.5, 6.5)])


def _warning(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.8)
    _polyline(p, [(12.0, 3.5), (21.0, 19.5), (3.0, 19.5), (12.0, 3.5)])
    p.drawLine(QPointF(12.0, 9.0), QPointF(12.0, 13.5))
    p.setBrush(c)
    p.drawEllipse(QPointF(12.0, 16.6), 1.1, 1.1)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _camera_group(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.7)
    p.drawRoundedRect(QRectF(2.5, 8.0, 12.5, 9.5), 2.0, 2.0)
    _polyline(p, [(15.0, 12.0), (21.0, 9.0), (21.0, 16.5), (15.0, 13.5)])
    p.drawEllipse(QPointF(8.6, 12.7), 2.2, 2.2)


def _power(p: QPainter, c: QColor) -> None:
    _pen(p, c, 1.9)
    path = QPainterPath(QPointF(6.8, 7.2))
    path.arcTo(QRectF(4.0, 4.5, 16.0, 16.0), 140, -280)
    p.drawPath(path)
    p.drawLine(QPointF(12, 3.0), QPointF(12, 11.0))


_DRAWERS = {
    "plus": _plus,
    "chevron-left": lambda p, c: _chevron(p, c, "left"),
    "chevron-right": lambda p, c: _chevron(p, c, "right"),
    "chevron-up": lambda p, c: _chevron(p, c, "up"),
    "chevron-down": lambda p, c: _chevron(p, c, "down"),
    "sliders": _sliders,
    "grid": _grid,
    "list": _list,
    "expand": _expand,
    "collapse": _collapse,
    "mic": lambda p, c: _mic(p, c, False),
    "mic-off": lambda p, c: _mic(p, c, True),
    "snapshot": _snapshot,
    "refresh": _refresh,
    "trash": _trash,
    "edit": _edit,
    "import": _download,
    "export": _upload,
    "play": _play,
    "pause": _pause,
    "close": _close,
    "pin": _pin,
    "eye": lambda p, c: _eye(p, c, False),
    "eye-off": lambda p, c: _eye(p, c, True),
    "check": _check,
    "warning": _warning,
    "cameras": _camera_group,
    "power": _power,
}


def pixmap(name: str, color: str = theme.TEXT, size: int = 18) -> QPixmap:
    """Dessine l'icône demandée dans un pixmap HiDPI."""
    drawer = _DRAWERS.get(name)
    canvas = size * _SCALE
    pm = QPixmap(canvas, canvas)
    pm.fill(Qt.GlobalColor.transparent)
    if drawer is None:
        return pm
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(canvas / 24.0, canvas / 24.0)
    drawer(painter, QColor(color))
    painter.end()
    pm.setDevicePixelRatio(float(_SCALE))
    return pm


def icon(name: str, color: str = theme.TEXT, size: int = 18) -> QIcon:
    key = (name, color, size)
    cached = _cache.get(key)
    if cached is None:
        cached = QIcon(pixmap(name, color, size))
        _cache[key] = cached
    return cached


def app_icon() -> QIcon:
    """Icône de l'application : objectif stylisé sur fond dégradé."""
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        unit = size / 24.0
        painter.scale(unit, unit)

        gradient = QLinearGradient(0, 0, 24, 24)
        gradient.setColorAt(0.0, QColor("#1b2f52"))
        gradient.setColorAt(1.0, QColor("#0d1725"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(0.5, 0.5, 23.0, 23.0), 5.5, 5.5)

        body = QRectF(2.2, 8.0, 13.6, 10.2)
        painter.setBrush(QColor(theme.ACCENT))
        painter.drawRoundedRect(body, 2.2, 2.2)
        lens = QPainterPath(QPointF(16.4, 12.2))
        for x, y in ((23.0, 8.2), (23.0, 18.0), (16.4, 15.0)):
            lens.lineTo(x, y)
        lens.closeSubpath()
        painter.drawPath(lens)

        painter.setBrush(QColor("#0a0d13"))
        painter.drawEllipse(QPointF(9.0, 13.1), 2.9, 2.9)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QPointF(9.0, 13.1), 1.15, 1.15)
        painter.end()

        result.addPixmap(pm)
    return result
