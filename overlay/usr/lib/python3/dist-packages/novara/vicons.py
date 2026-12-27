"""Icônes vectorielles Novara dessinées en code (aucun emoji, aucun fichier image) + bouton à animation de survol."""

from __future__ import annotations

import math

from PyQt5.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import QPushButton

KINDS = ("gear", "lock", "power", "volume", "mute", "sun", "folder", "file", "bell", "search")


def _paint(kind: str, p: QPainter, s: float) -> None:
    """Dessine l'icône `kind` dans un carré s × s (trait arrondi, style linéaire épuré)."""
    u = s / 24.0
    p.scale(u, u)
    if kind == "gear":
        p.drawEllipse(QPointF(12, 12), 3.2, 3.2)
        p.drawEllipse(QPointF(12, 12), 7.0, 7.0)
        for i in range(8):
            a = math.radians(i * 45)
            p.drawLine(QPointF(12 + 7.0 * math.cos(a), 12 + 7.0 * math.sin(a)), QPointF(12 + 9.6 * math.cos(a), 12 + 9.6 * math.sin(a)))
    elif kind == "lock":
        p.drawRoundedRect(QRectF(5, 10.5, 14, 10), 2.5, 2.5)
        path = QPainterPath()
        path.moveTo(8, 10.5)
        path.lineTo(8, 8)
        path.arcTo(QRectF(8, 3, 8, 10), 180, -180)
        path.lineTo(16, 10.5)
        p.drawPath(path)
    elif kind == "power":
        p.drawArc(QRectF(4.5, 5, 15, 15), 120 * 16, 300 * 16)       # arc ouvert vers le haut (de 120° à 60°, sens antihoraire)
        p.drawLine(QPointF(12, 3), QPointF(12, 11))
    elif kind in ("volume", "mute"):
        sp = QPainterPath()
        sp.moveTo(4, 9.5)
        sp.lineTo(8, 9.5)
        sp.lineTo(13, 5)
        sp.lineTo(13, 19)
        sp.lineTo(8, 14.5)
        sp.lineTo(4, 14.5)
        sp.closeSubpath()
        p.drawPath(sp)
        if kind == "volume":
            p.drawArc(QRectF(10, 8, 8, 8), -50 * 16, 100 * 16)
            p.drawArc(QRectF(8, 5, 14, 14), -50 * 16, 100 * 16)
        else:
            p.drawLine(QPointF(16.5, 9.5), QPointF(21.5, 14.5))
            p.drawLine(QPointF(21.5, 9.5), QPointF(16.5, 14.5))
    elif kind == "sun":
        p.drawEllipse(QPointF(12, 12), 4, 4)
        for i in range(8):
            a = math.radians(i * 45)
            p.drawLine(QPointF(12 + 7 * math.cos(a), 12 + 7 * math.sin(a)), QPointF(12 + 9.5 * math.cos(a), 12 + 9.5 * math.sin(a)))
    elif kind == "folder":
        path = QPainterPath()
        path.moveTo(3, 7)
        path.lineTo(3, 18)
        path.quadTo(3, 19.5, 4.5, 19.5)
        path.lineTo(19.5, 19.5)
        path.quadTo(21, 19.5, 21, 18)
        path.lineTo(21, 9.5)
        path.quadTo(21, 8, 19.5, 8)
        path.lineTo(12, 8)
        path.lineTo(10, 5.5)
        path.lineTo(4.5, 5.5)
        path.quadTo(3, 5.5, 3, 7)
        p.drawPath(path)
    elif kind == "file":
        path = QPainterPath()
        path.moveTo(6, 3.5)
        path.lineTo(14, 3.5)
        path.lineTo(19, 8.5)
        path.lineTo(19, 20.5)
        path.lineTo(6, 20.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(14, 3.5), QPointF(14, 8.5))
        p.drawLine(QPointF(14, 8.5), QPointF(19, 8.5))
    elif kind == "bell":
        path = QPainterPath()
        path.moveTo(6, 17)
        path.lineTo(6, 11)
        path.arcTo(QRectF(6, 4, 12, 14), 180, -180)
        path.lineTo(18, 17)
        path.closeSubpath()
        p.drawPath(path)
        p.drawArc(QRectF(10, 17.5, 4, 3), 180 * 16, 180 * 16)
    elif kind == "search":
        p.drawEllipse(QPointF(10.5, 10.5), 6, 6)
        p.drawLine(QPointF(15, 15), QPointF(20, 20))


def pixmap(kind: str, color: str = "#f6e9f0", size: int = 48, width: float = 1.8) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), width * size / 24.0)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    _paint(kind, p, float(size))
    p.end()
    return pm


def icon(kind: str, color: str = "#f6e9f0") -> QIcon:
    return QIcon(pixmap(kind, color))


class IconButton(QPushButton):
    """Bouton à icône vectorielle : l'icône grossit en douceur au survol (animation d'iconSize, 140 ms)."""

    def __init__(self, kind: str, tip: str = "", base: int = 20, grow: int = 3):
        super().__init__()
        self.kind, self.base, self.grow = kind, base, grow
        self.setIcon(icon(kind))
        self.setIconSize(QSize(base, base))
        self.setToolTip(tip)
        self.anim = QPropertyAnimation(self, b"iconSize", self)
        self.anim.setDuration(140)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

    def set_kind(self, kind: str) -> None:
        self.kind = kind
        self.setIcon(icon(kind))

    def _to(self, px: int) -> None:
        self.anim.stop()
        self.anim.setStartValue(self.iconSize())
        self.anim.setEndValue(QSize(px, px))
        self.anim.start()

    def enterEvent(self, e):
        self._to(self.base + self.grow)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._to(self.base)
        super().leaveEvent(e)
