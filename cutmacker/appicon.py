"""Vector app icon for Cut-Macker.

The icon is drawn with ``QPainter`` on a 256-unit design grid and can be
rendered at any size, so the same code produces the 44 px window mark, the
256 px runtime icon and the 1024 px packaging icon used by PyInstaller.

Painting goes through ``QImage`` so it also works headless (CI / icon export);
``QPixmap`` is only used when a real GUI application is running.
"""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)

DESIGN_SIZE = 256


def _paint(painter: QPainter) -> None:
    """Draw the icon into ``painter``, which must be scaled to the design grid."""
    grad = QLinearGradient(20, 18, 240, 240)
    grad.setColorAt(0, QColor("#C9B5EF"))
    grad.setColorAt(0.55, QColor("#9A7BDB"))
    grad.setColorAt(1, QColor("#6746B4"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(grad)
    painter.drawRoundedRect(QRectF(8, 8, 240, 240), 58, 58)

    # Isometric cube.
    top = QPolygonF([QPointF(128, 48), QPointF(202, 88), QPointF(128, 128), QPointF(54, 88)])
    left = QPolygonF([QPointF(54, 88), QPointF(128, 128), QPointF(128, 208), QPointF(54, 168)])
    right = QPolygonF([QPointF(128, 128), QPointF(202, 88), QPointF(202, 168), QPointF(128, 208)])
    painter.setBrush(QColor(255, 255, 255, 210))
    painter.drawPolygon(top)
    painter.setBrush(QColor(255, 255, 255, 130))
    painter.drawPolygon(left)
    painter.setBrush(QColor(255, 255, 255, 175))
    painter.drawPolygon(right)

    painter.setPen(QPen(QColor(103, 70, 180), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(148, 170), QPointF(177, 145))


def app_icon_image(size: int = DESIGN_SIZE) -> QImage:
    """Render the icon into a transparent ``QImage`` (works without a GUI)."""
    size = max(16, int(size))
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size / DESIGN_SIZE, size / DESIGN_SIZE)
    _paint(painter)
    painter.end()
    return image


def app_icon_pixmap(size: int = DESIGN_SIZE) -> QPixmap:
    """Render the icon into a ``QPixmap`` (needs a running QGuiApplication)."""
    return QPixmap.fromImage(app_icon_image(size))


def app_icon() -> QIcon:
    """Runtime icon: ``QIcon`` backed by a 256 px pixmap."""
    return QIcon(app_icon_pixmap(DESIGN_SIZE))
