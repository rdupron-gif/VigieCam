"""Petits composants réutilisables : point d'état, libellé tronqué, boutons à icône."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QToolButton, QWidget

from . import icons, theme


class StatusDot(QWidget):
    """Pastille colorée : verte en direct, orange en connexion (animée), rouge en erreur."""

    def __init__(self, size: int = 10, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = size
        self._status = "off"
        self._angle = 0
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(90)
        self._timer.timeout.connect(self._spin)

    def set_status(self, status: str) -> None:
        if status == self._status:
            return
        self._status = status
        if status == "connecting":
            self._timer.start()
        else:
            self._timer.stop()
            self._angle = 0
        self.update()

    def _spin(self) -> None:
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        color = QColor(theme.STATUS_COLORS.get(self._status, theme.MUTED))
        inset = 1.2
        rect = QRectF(inset, inset, self._size - 2 * inset, self._size - 2 * inset)

        if self._status == "connecting":
            pen = QPen(color)
            pen.setWidthF(1.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawArc(rect, int(self._angle * 16), int(220 * 16))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(rect)
            if self._status == "playing":
                glow = QColor(color)
                glow.setAlpha(60)
                painter.setBrush(glow)
                painter.drawEllipse(rect.adjusted(-1.6, -1.6, 1.6, 1.6).intersected(QRectF(0, 0, self._size, self._size)))


class ElidedLabel(QLabel):
    """Libellé qui tronque proprement son texte quand la place manque."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._full = text
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(20)

    def setText(self, text: str) -> None:  # noqa: N802 - API Qt
        self._full = text or ""
        self._refresh()

    def text(self) -> str:  # noqa: N802 - API Qt
        return self._full

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        metrics = self.fontMetrics()
        elided = metrics.elidedText(self._full, Qt.TextElideMode.ElideRight, max(20, self.width() - 2))
        super().setText(elided)
        self.setToolTip(self._full if elided != self._full else "")


def icon_button(
    name: str,
    tooltip: str = "",
    *,
    size: int = 18,
    color: str = theme.TEXT,
    checkable: bool = False,
    object_name: str = "",
    icon_size: int | None = None,
) -> QToolButton:
    """Bouton plat avec icône vectorielle et info-bulle."""
    button = QToolButton()
    button.setIcon(icons.icon(name, color, size))
    button.setIconSize(QSize(icon_size or size, icon_size or size))
    button.setToolTip(tooltip)
    button.setCheckable(checkable)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setAutoRaise(True)
    button.setProperty("vcIconName", name)
    button.setProperty("vcIconColor", color)
    button.setProperty("vcIconPixel", size)
    if object_name:
        button.setObjectName(object_name)
    return button


def set_button_icon(button: QToolButton, name: str, color: str | None = None) -> None:
    """Change l'icône d'un bouton créé par :func:`icon_button`."""
    color = color or str(button.property("vcIconColor") or theme.TEXT)
    size = int(button.property("vcIconPixel") or 18)
    button.setIcon(icons.icon(name, color, size))
    button.setProperty("vcIconName", name)
    button.setProperty("vcIconColor", color)


def divider(vertical: bool = True) -> QFrame:
    line = QFrame()
    line.setObjectName("Separator")
    line.setFrameShape(QFrame.Shape.VLine if vertical else QFrame.Shape.HLine)
    if vertical:
        line.setFixedWidth(1)
        line.setFixedHeight(18)
    else:
        line.setFixedHeight(1)
    line.setStyleSheet(f"background: {theme.BORDER}; border: none;")
    return line


def title_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "title")
    return label


def hint_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "hint")
    label.setWordWrap(True)
    return label


def bold(label: QLabel, weight: QFont.Weight = QFont.Weight.DemiBold) -> QLabel:
    font = label.font()
    font.setWeight(weight)
    label.setFont(font)
    return label
