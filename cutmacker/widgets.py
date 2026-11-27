"""Reusable visual components for the Cut-Macker shell."""

from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme


# ---------------------------------------------------------------------------
# Small building blocks
# ---------------------------------------------------------------------------


class Separator(QFrame):
    def __init__(self, vertical: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if vertical:
            self.setFixedSize(1, 26)
        else:
            self.setFixedHeight(1)
        self.setStyleSheet(f"background: {theme.BORDER}; border: none;")


class ColorDot(QWidget):
    def __init__(self, color: str = theme.ACCENT, size: int = 10, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color
        self._size = size
        self.setFixedSize(size + 4, size + 4)

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(35, 27, 50, 32), 1))
        p.setBrush(QColor(self._color))
        p.drawEllipse(self.rect().adjusted(2, 2, -2, -2))


# ---------------------------------------------------------------------------
# Icon button
# ---------------------------------------------------------------------------


class IconButton(QAbstractButton):
    def __init__(
        self,
        icon_name: str,
        *,
        size: int = 36,
        icon_size: int = 20,
        kind: str = "toolbar",
        tooltip: str = "",
        checkable: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._icon_size = icon_size
        self._kind = kind
        self._hovered = False
        self.setCheckable(checkable)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if tooltip:
            self.setToolTip(tooltip)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_icon_name(self, name: str) -> None:
        self._icon_name = name
        self.update()

    def icon_name(self) -> str:
        return self._icon_name

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = 6.0 if self._kind != "circle" else rect.width() / 2
        checked = self.isChecked()
        pressed = self.isDown()
        close = self._kind == "close"
        color = theme.TEXT_SOFT

        fill: QColor | None = None
        border: QColor | None = None
        if close and self._hovered:
            fill = QColor("#FBE9EE")
            color = "#B55470"
        elif checked:
            fill = QColor(theme.ACCENT_SOFT)
            border = QColor(theme.ACCENT_LINE)
            color = theme.ACCENT_STRONG
        elif self._hovered:
            fill = QColor("#F1EBFA") if self._kind != "ghost" else QColor(255, 255, 255, 24)
            color = theme.TEXT
        elif self._kind == "soft":
            fill = QColor(theme.SURFACE_2)

        if pressed:
            fill = QColor(theme.ACCENT_SOFT_2) if fill is None else fill.darker(104)

        if fill is not None:
            p.setPen(QPen(border, 1.0) if border is not None else Qt.PenStyle.NoPen)
            p.setBrush(fill)
            if self._kind == "circle":
                p.drawEllipse(rect)
            else:
                p.drawRoundedRect(rect, radius, radius)

        if not self.isEnabled():
            color = theme.FAINT
        icon_rect = QRectF(
            (self.width() - self._icon_size) / 2,
            (self.height() - self._icon_size) / 2,
            self._icon_size,
            self._icon_size,
        )
        icons.draw_icon(p, self._icon_name, color, icon_rect)


# ---------------------------------------------------------------------------
# Text button
# ---------------------------------------------------------------------------


class TextButton(QAbstractButton):
    def __init__(
        self,
        text: str,
        *,
        icon_name: str | None = None,
        chevron: bool = False,
        kind: str = "soft",
        font_size: float = 11.0,
        height: int = 34,
        radius: int = 9,
        parent: QWidget | None = None,
        tooltip: str = "",
        bold: bool = False,
    ) -> None:
        super().__init__(parent)
        self._text = text
        self._icon_name = icon_name
        self._chevron = chevron
        self._kind = kind
        self._font_size = font_size
        self._radius = min(radius, 6)
        self._hovered = False
        self._bold = bold
        self.setFixedHeight(height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if tooltip:
            self.setToolTip(tooltip)

    def setText(self, text: str) -> None:  # noqa: N802
        self._text = text
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return self._text

    def set_icon_name(self, name: str) -> None:
        self._icon_name = name
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:  # noqa: N802
        fm = QFontMetricsF(theme.font(self._font_size, QFont.Weight.DemiBold if self._bold else QFont.Weight.Medium))
        width = fm.horizontalAdvance(self._text) + 24
        if self._icon_name:
            width += 21
        if self._chevron:
            width += 17
        return QSize(int(width), self.height())

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        checked = self.isChecked()
        if self._kind == "account":
            fill = QColor("#F3EDFC") if not checked else QColor(theme.ACCENT_SOFT)
            border = QColor(theme.BORDER)
        elif self._kind == "transparent":
            fill = QColor(255, 255, 255, 0) if not self._hovered else QColor(255, 255, 255, 120)
            border = QColor(0, 0, 0, 0)
        elif self._kind == "saved":
            fill = QColor(255, 255, 255, 0) if not self._hovered else QColor(theme.SURFACE_2)
            border = QColor(0, 0, 0, 0)
        else:
            fill = QColor(theme.SURFACE_2) if not self._hovered else QColor(theme.ACCENT_SOFT_2)
            border = QColor(theme.BORDER)
        if checked:
            fill = QColor(theme.ACCENT_SOFT)
            border = QColor(theme.ACCENT_LINE)
        p.setPen(QPen(border, 1.0) if border.alpha() else Qt.PenStyle.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(rect, self._radius, self._radius)

        fm = QFontMetricsF(theme.font(self._font_size, QFont.Weight.DemiBold if self._bold else QFont.Weight.Medium))
        x = rect.left() + 12
        if self._icon_name:
            icon_size = 15
            icons.draw_icon(
                p,
                self._icon_name,
                theme.TEXT_SOFT if not checked else theme.ACCENT_STRONG,
                QRectF(x, rect.center().y() - icon_size / 2, icon_size, icon_size),
            )
            x += 20
        p.setPen(QColor(theme.ACCENT_STRONG if checked else theme.TEXT))
        p.setFont(theme.font(self._font_size, QFont.Weight.DemiBold if self._bold else QFont.Weight.Medium))
        text_right = rect.right() - (22 if self._chevron else 11)
        p.drawText(
            QRectF(x, rect.top(), max(0, text_right - x), rect.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._text,
        )
        if self._chevron:
            icons.draw_icon(
                p,
                "chevron_down",
                theme.MUTED,
                QRectF(rect.right() - 19, rect.center().y() - 7, 12, 14),
            )


# ---------------------------------------------------------------------------
# Account chip
# ---------------------------------------------------------------------------


class AccountButton(QAbstractButton):
    def __init__(self, name: str = "本地用户", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._name = name
        self._hovered = False
        self.setFixedSize(theme.px(108), theme.px(30))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip("账户与帮助")

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._hovered:
            p.setPen(QPen(QColor(theme.BORDER), 1))
            p.setBrush(QColor(theme.SURFACE_2))
            p.drawRoundedRect(rect, 5, 5)
        icons.draw_icon(p, "user", theme.MUTED, QRectF(8, 8, 14, 14))
        p.setPen(QColor(theme.TEXT_SOFT))
        p.setFont(theme.font(10.5, QFont.Weight.Medium))
        p.drawText(
            QRectF(28, 0, 66, self.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._name,
        )
        icons.draw_icon(p, "chevron_down", theme.FAINT, QRectF(self.width() - 16, 11, 9, 9))


# ---------------------------------------------------------------------------
# Brand
# ---------------------------------------------------------------------------


class BrandButton(QAbstractButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(theme.px(208), theme.px(58))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip("项目菜单")
        self._hovered = False

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(6, 5, -6, -5)
        if self._hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.SURFACE_2))
            p.drawRoundedRect(rect, 5, 5)

        logo = QRectF(8, 14, 30, 30)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.ACCENT_STRONG))
        p.drawRoundedRect(logo, 7, 7)

        # Restrained white isometric cube mark.
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawPolygon(
            QPolygonF([QPointF(15, 25), QPointF(23, 21), QPointF(31, 25), QPointF(23, 29)])
        )
        p.setBrush(QColor(255, 255, 255, 150))
        p.drawPolygon(
            QPolygonF([QPointF(15, 25), QPointF(23, 29), QPointF(23, 38), QPointF(15, 34)])
        )
        p.setBrush(QColor(255, 255, 255, 195))
        p.drawPolygon(
            QPolygonF([QPointF(23, 29), QPointF(31, 25), QPointF(31, 34), QPointF(23, 38)])
        )

        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.font(13.5, QFont.Weight.Bold, letter_spacing=0.6, family=theme.brand_family()))
        p.drawText(
            QRectF(47, 10, 150, 24),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "CUT-MACKER",
        )
        p.setPen(QColor(theme.MUTED))
        p.setFont(theme.font(9, QFont.Weight.Normal, family=theme.ui_family()))
        p.drawText(
            QRectF(48, 31, 130, 15),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "三维设计",
        )
        icons.draw_icon(p, "chevron_down", theme.MUTED, QRectF(self.width() - 22, 23, 11, 11))


class SearchField(QFrame):
    textChanged = pyqtSignal(str)

    def __init__(self, placeholder: str = "Search objects", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(theme.px(32))
        self.setStyleSheet(
            f"SearchField {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 4px; }}"
            f"SearchField:focus-within {{ background: white; border: 1px solid {theme.ACCENT_LINE}; }}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 9, 0)
        layout.setSpacing(7)
        self._icon = QLabel()
        self._icon.setPixmap(icons.make_icon("search", theme.MUTED, 15).pixmap(15, 15))
        self._icon.setFixedSize(15, 15)
        layout.addWidget(self._icon)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setStyleSheet(
            f"QLineEdit {{ background: transparent; border: none; padding: 0; font-size: {theme.fs(12)}; color: {theme.TEXT}; }}"
        )
        self.edit.textChanged.connect(self.textChanged)
        layout.addWidget(self.edit, 1)

    def set_placeholder(self, text: str) -> None:
        self.edit.setPlaceholderText(text)


# ---------------------------------------------------------------------------
# Toast
# ---------------------------------------------------------------------------


class Toast(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._text = ""
        self._kind = "info"
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(18)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(52, 36, 83, 40))
        self.setGraphicsEffect(shadow)

    def show_message(self, text: str, kind: str = "info", duration: int = 2800) -> None:
        self._text = text
        self._kind = kind
        fm = QFontMetricsF(theme.font(11, QFont.Weight.Medium))
        width = int(min(560, fm.horizontalAdvance(text) + 56))
        self.setFixedSize(width, 34)
        self._reposition()
        self.show()
        self.raise_()
        self.update()
        self._timer.start(duration)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent:
            self.move((parent.width() - self.width()) // 2, 84)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 6, 6)
        icon = "check" if self._kind == "success" else "sparkle"
        color = theme.ACCENT if self._kind != "warn" else "#B77487"
        icons.draw_icon(p, icon, color, QRectF(14, 9, 15, 15))
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.font(11, QFont.Weight.Medium))
        p.drawText(
            QRectF(37, 0, self.width() - 50, self.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._text,
        )


# ---------------------------------------------------------------------------
# Window controls / grips
# ---------------------------------------------------------------------------


class InvisibleSizeGrip(QSizeGrip):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(theme.MUTED), 1.2))
        for i, size in enumerate((4, 8, 12)):
            p.drawLine(self.width() - size, self.height() - 3, self.width() - 3, self.height() - size)


class WindowBorder(QWidget):
    """A thin topmost rounded outline for the custom desktop window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._radius = 12
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_corner_radius(self, radius: int) -> None:
        self._radius = max(0, int(radius))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        r = min(self._radius, rect.width() / 2, rect.height() / 2)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, r, r)


class EmptyWidget(QWidget):
    """Tiny helper that doesn't paint a background."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
