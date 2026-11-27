"""Right-hand inspector, object browser and material library."""

from __future__ import annotations

import math
import sys
from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QAbstractButton,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .geometry import Object3D, Scene, hex_to_rgb
from .widgets import ColorDot, IconButton, SearchField, Separator, TextButton

UNIT_FACTORS = {"mm": 1.0, "cm": 10.0, "in": 25.4}


def fmt(value: float, decimals: int = 1) -> str:
    if abs(value - round(value)) < 0.05:
        return str(int(round(value)))
    return f"{value:.{decimals}f}".rstrip("0").rstrip(".")


TYPE_LABELS = {
    "box": "实体 · 长方体",
    "cylinder": "实体 · 圆柱",
    "frustum": "实体 · 圆台",
    "cone": "实体 · 圆锥",
    "sphere": "实体 · 球体",
    "torus": "实体 · 圆环",
    "pyramid": "实体 · 棱锥",
    "leaf": "实体 · 叶片",
    "compound": "组合实体",
    "rounded": "实体 · 已倒圆角",
    "extruded": "实体 · 拉伸",
    "mirrored": "实体 · 镜像",
    "boolean": "实体 · 布尔",
    "shell": "实体 · 抽壳",
    "chamfered": "实体 · 倒角",
    "text": "实体 · 文字",
    "split": "实体 · 分割",
    "revolved": "实体 · 旋转成型",
    "loft": "实体 · 放样",
    "sketch": "草图",
}


# ---------------------------------------------------------------------------
# Segmented tabs
# ---------------------------------------------------------------------------


class SegmentedTabs(QWidget):
    tab_changed = pyqtSignal(int)

    def __init__(self, labels: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.labels = labels
        self.current = 0
        self._hover = -1
        self.setFixedHeight(theme.px(31))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def _rects(self) -> list[QRectF]:
        inner = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        gap = 2.0
        width = (inner.width() - gap * (len(self.labels) - 1)) / len(self.labels)
        return [QRectF(inner.left() + i * (width + gap), inner.top(), width, inner.height()) for i in range(len(self.labels))]

    def _index_at(self, pos: QPointF) -> int:
        for i, rect in enumerate(self._rects()):
            if rect.contains(pos):
                return i
        return -1

    def set_current(self, index: int, emit: bool = True) -> None:
        if 0 <= index < len(self.labels) and index != self.current:
            self.current = index
            self.update()
            if emit:
                self.tab_changed.emit(index)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        index = self._index_at(event.position())
        if index >= 0:
            self.set_current(index)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        hover = self._index_at(event.position())
        if hover != self._hover:
            self._hover = hover
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = -1
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        for i, (label, rect) in enumerate(zip(self.labels, self._rects())):
            if i == self.current:
                color = theme.ACCENT_STRONG
                weight = QFont.Weight.DemiBold
            elif i == self._hover:
                color = theme.TEXT
                weight = QFont.Weight.Medium
            else:
                color = theme.MUTED
                weight = QFont.Weight.Normal
            p.setPen(QColor(color))
            p.setFont(theme.font(11.2, weight))
            p.drawText(rect.adjusted(0, 0, 0, -1), Qt.AlignmentFlag.AlignCenter, label)
            if i == self.current:
                p.setPen(QPen(QColor(theme.ACCENT), 2))
                p.drawLine(
                    QPointF(rect.left() + 12, self.height() - 2),
                    QPointF(rect.right() - 12, self.height() - 2),
                )


class ObjectThumb(QWidget):
    def __init__(self, obj: Object3D, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.obj = obj
        self.icon_name = self._icon_name()
        self.setFixedSize(30, 30)

    def _icon_name(self) -> str:
        name = self.obj.name.lower()
        if "leaf" in name or "rosette" in name:
            return "sparkle"
        kind = self.obj.mesh.kind
        if kind == "rounded":
            return "fillet"
        if kind == "extruded":
            return "sketch"
        if kind == "mirrored":
            return "pattern"
        if kind == "boolean":
            return "combine"
        if kind == "shell":
            return "shell"
        if kind == "chamfered":
            return "chamfer"
        if kind == "text":
            return "text"
        if kind == "split":
            return "split"
        if kind == "revolved":
            return "revolve"
        if kind == "loft":
            return "loft"
        if kind == "sketch":
            return "sketch"
        if kind in ("box", "cylinder", "sphere", "cone", "torus", "pyramid", "frustum"):
            return "cylinder" if kind == "frustum" else kind
        if kind == "compound":
            if "pot" in name or "soil" in name:
                return "cylinder"
            return "cube"
        return "cube"

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1, 1, 28, 28)
        p.setPen(QPen(QColor(255, 255, 255, 160), 1))
        p.setBrush(QColor(self.obj.color).lighter(118))
        p.drawRoundedRect(rect, 8, 8)
        p.setPen(Qt.PenStyle.NoPen)
        icons.draw_icon(p, self.icon_name, QColor(theme.TEXT_SOFT).name(), QRectF(7, 7, 16, 16))


class ObjectRow(QWidget):
    selected = pyqtSignal(str, bool)
    visibility_toggled = pyqtSignal(str)
    frame_requested = pyqtSignal(str)

    def __init__(self, obj: Object3D, unit_factor: float = 1.0, unit: str = "mm", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.obj = obj
        self._unit_factor = unit_factor
        self._unit = unit
        self._selected = False
        self._hovered = False
        self.setFixedHeight(theme.px(46))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 4, 5, 4)
        layout.setSpacing(8)
        self.thumb = ObjectThumb(obj)
        layout.addWidget(self.thumb)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(0)
        self.name_label = QLabel(obj.name)
        self.name_label.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(12)}; font-weight: 600;")
        self.type_label = QLabel(self._subtitle())
        self.type_label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.8)};")
        text_box.addWidget(self.name_label)
        text_box.addWidget(self.type_label)
        layout.addLayout(text_box, 1)

        self.eye = IconButton(
            "eye" if obj.visible else "eye_off",
            size=25,
            icon_size=15,
            kind="ghost",
            tooltip="隐藏对象" if obj.visible else "显示对象",
        )
        self.eye.clicked.connect(self._toggle_visibility)
        layout.addWidget(self.eye)
        self.setToolTip(self._dimension_tooltip())
        self._refresh_eye()

    def _subtitle(self) -> str:
        return TYPE_LABELS.get(self.obj.mesh.kind, "实体")

    def _dimension_tooltip(self) -> str:
        size = self.obj.mesh.size()
        f = 1.0 / self._unit_factor
        return (
            f"{fmt(size[0] * self.obj.scale[0] * f)} × {fmt(size[1] * self.obj.scale[1] * f)} × "
            f"{fmt(size[2] * self.obj.scale[2] * f)} {self._unit}"
        )

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self.update()

    def set_unit(self, factor: float, unit: str) -> None:
        self._unit_factor = factor
        self._unit = unit
        self.type_label.setText(self._subtitle())

    def refresh_visibility(self) -> None:
        self._refresh_eye()
        self.update()

    def _refresh_eye(self) -> None:
        self.eye.set_icon_name("eye" if self.obj.visible else "eye_off")
        self.eye.setToolTip("隐藏对象" if self.obj.visible else "显示对象")
        self.eye.setEnabled(True)

    def _toggle_visibility(self) -> None:
        self.visibility_toggled.emit(self.obj.id)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            additive = bool(event.modifiers() & (Qt.KeyboardModifier.MetaModifier | Qt.KeyboardModifier.ControlModifier))
            self.selected.emit(self.obj.id, additive)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.frame_requested.emit(self.obj.id)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._selected:
            p.setPen(QPen(QColor(theme.ACCENT_LINE), 1))
            p.setBrush(QColor(theme.ACCENT_SOFT))
            p.drawRoundedRect(rect, 4, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.ACCENT))
            p.drawRect(QRectF(rect.left() + 1, rect.top() + 10, 2, 25))
        elif self._hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.SURFACE_2))
            p.drawRoundedRect(rect, 4, 4)


# ---------------------------------------------------------------------------
# Transform fields
# ---------------------------------------------------------------------------


class CommitSpinBox(QDoubleSpinBox):
    edit_started = pyqtSignal()
    edit_finished = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._editing = False
        self.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.setKeyboardTracking(True)
        self.setDecimals(2)
        self.setRange(-100000.0, 100000.0)
        self.setSingleStep(1.0)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.setFixedHeight(theme.px(28))
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(
            f"QDoubleSpinBox {{ background: white; border: 1px solid {theme.BORDER}; border-radius: 4px; "
            f"padding: 2px 6px; font-size: {theme.fs(11)}; color: {theme.TEXT}; }}"
            f"QDoubleSpinBox:focus {{ border: 1px solid {theme.ACCENT_LINE}; }}"
        )
        self.editingFinished.connect(self._finish)

    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        if not self._editing:
            self._editing = True
            self.edit_started.emit()

    def focusOutEvent(self, event) -> None:  # noqa: N802
        super().focusOutEvent(event)
        self._finish()

    def _finish(self) -> None:
        if self._editing:
            self._editing = False
            self.edit_finished.emit()


class AxisFields(QWidget):
    value_changed = pyqtSignal(int, float)
    edit_started = pyqtSignal()
    edit_finished = pyqtSignal()

    def __init__(self, axes: tuple[str, str, str] = ("X", "Y", "Z"), parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.spins: list[CommitSpinBox] = []
        for i, axis in enumerate(axes):
            box = QVBoxLayout()
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(2)
            label = QLabel(axis)
            label.setStyleSheet(f"color: {theme.FAINT}; font-size: {theme.fs(8.5)}; font-weight: 600;")
            spin = CommitSpinBox()
            spin.valueChanged.connect(lambda value, index=i: self.value_changed.emit(index, value))
            spin.edit_started.connect(self.edit_started)
            spin.edit_finished.connect(self.edit_finished)
            box.addWidget(label)
            box.addWidget(spin)
            layout.addLayout(box, 1)
            self.spins.append(spin)

    def set_values(self, values: tuple[float, float, float]) -> None:
        for spin, value in zip(self.spins, values):
            if spin.hasFocus():
                continue
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)


class TransformCard(QFrame):
    edit_started = pyqtSignal()
    edit_finished = pyqtSignal()
    value_changed = pyqtSignal(str, int, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TransformCard")
        self.setMinimumWidth(0)
        self.setStyleSheet(
            f"#TransformCard {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 4px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 10, 11, 11)
        layout.setSpacing(7)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title = QLabel("变换")
        title.setStyleSheet(f"color: {theme.TEXT_SOFT}; background: transparent; font-size: {theme.fs(10.5)}; font-weight: 600;")
        header.addWidget(title)
        header.addStretch(1)
        self.dims = QLabel("")
        self.dims.setStyleSheet(f"color: {theme.FAINT}; font-size: {theme.fs(8.5)};")
        header.addWidget(self.dims)
        layout.addLayout(header)

        self.position = self._group(layout, "位置", ("X", "Y", "Z"), "position")
        self.rotation = self._group(layout, "旋转", ("X", "Y", "Z"), "rotation")
        self.scale = self._group(layout, "缩放", ("X", "Y", "Z"), "scale")

    def _group(self, layout: QVBoxLayout, label: str, axes: tuple[str, str, str], key: str) -> AxisFields:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        tag = QLabel(label)
        tag.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(8.8)};")
        row.addWidget(tag)
        row.addStretch(1)
        if key == "position":
            self.unit_tag = QLabel("mm")
            self.unit_tag.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.5)};")
            row.addWidget(self.unit_tag)
        elif key == "rotation":
            deg = QLabel("°")
            deg.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.5)};")
            row.addWidget(deg)
        else:
            fac = QLabel("倍")
            fac.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.5)};")
            row.addWidget(fac)
        layout.addLayout(row)
        fields = AxisFields(axes)
        fields.value_changed.connect(lambda axis, value, k=key: self.value_changed.emit(k, axis, value))
        fields.edit_started.connect(self.edit_started)
        fields.edit_finished.connect(self.edit_finished)
        layout.addWidget(fields)
        return fields

    def set_unit(self, unit: str) -> None:
        self.unit_tag.setText(unit)


# ---------------------------------------------------------------------------
# Library cards
# ---------------------------------------------------------------------------


class LibraryCard(QAbstractButton):
    def __init__(self, kind: str, title: str, subtitle: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.title = title
        self.subtitle = subtitle
        self._hovered = False
        self.setFixedHeight(94)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"添加{title}")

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
        p.setPen(QPen(QColor(theme.ACCENT_LINE) if self._hovered else QColor(theme.BORDER), 1))
        p.setBrush(QColor(theme.ACCENT_SOFT_2) if self._hovered else QColor(theme.WHITE))
        p.drawRoundedRect(rect, 11, 11)
        icon_bubble = QRectF(10, 10, 32, 32)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.SURFACE_3) if not self._hovered else QColor(theme.ACCENT_SOFT))
        p.drawRoundedRect(icon_bubble, 9, 9)
        icons.draw_icon(p, self.kind, theme.ACCENT_STRONG if self._hovered else theme.ACCENT, QRectF(18, 18, 16, 16))
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.font(10.4, QFont.Weight.DemiBold))
        p.drawText(QRectF(11, 49, rect.width() - 20, 18), Qt.AlignmentFlag.AlignLeft, self.title)
        p.setPen(QColor(theme.MUTED))
        p.setFont(theme.font(8.1))
        p.drawText(QRectF(11, 66, rect.width() - 20, 16), Qt.AlignmentFlag.AlignLeft, self.subtitle)
        # Hover plus affordance.
        if self._hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.ACCENT_SOFT))
            p.drawEllipse(QRectF(rect.right() - 28, 10, 18, 18))
            icons.draw_icon(p, "plus", theme.ACCENT_STRONG, QRectF(rect.right() - 24, 14, 10, 10))


class MaterialSwatch(QAbstractButton):
    def __init__(self, name: str, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.name = name
        self.color = color
        self._hovered = False
        self._active = False
        self.setFixedHeight(theme.px(68))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"应用{name}")

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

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
        border = theme.ACCENT_LINE if (self._hovered or self._active) else theme.BORDER
        p.setPen(QPen(QColor(border), 1.2 if self._active else 1))
        p.setBrush(QColor(theme.WHITE))
        p.drawRoundedRect(rect, 4, 4)
        swatch = QRectF(9, 9, 30, 30)
        grad = QLinearGradient(swatch.topLeft(), swatch.bottomRight())
        base = QColor(self.color)
        grad.setColorAt(0, base.lighter(132))
        grad.setColorAt(0.58, base)
        grad.setColorAt(1, base.darker(122))
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        p.setBrush(grad)
        p.drawRoundedRect(swatch, 4, 4)
        # A soft highlight makes the swatch read as a material chip.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 145))
        p.drawEllipse(QRectF(swatch.left() + 6, swatch.top() + 5, 12, 8))
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.font(10, QFont.Weight.Medium))
        p.drawText(QRectF(10, 44, rect.width() - 18, 16), Qt.AlignmentFlag.AlignLeft, self.name)
        if self._active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.ACCENT))
            p.drawEllipse(QRectF(rect.right() - 20, 13, 9, 9))
            icons.draw_icon(p, "check", "#FFFFFF", QRectF(rect.right() - 19, 14, 7, 7))


class QuickTile(QAbstractButton):
    def __init__(self, kind: str, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.title = title
        self._hovered = False
        self.setFixedHeight(theme.px(44))
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"Add {title.lower()}")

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
        p.setPen(QPen(QColor(theme.ACCENT_LINE) if self._hovered else QColor(theme.BORDER), 1))
        p.setBrush(QColor(theme.ACCENT_SOFT_2) if self._hovered else QColor(theme.WHITE))
        p.drawRoundedRect(rect, 4, 4)
        icons.draw_icon(p, self.kind, theme.ACCENT_STRONG if self._hovered else theme.ACCENT, QRectF(8, 14, 15, 15))
        p.setPen(QColor(theme.TEXT_SOFT if self._hovered else theme.MUTED))
        p.setFont(theme.font(9.6, QFont.Weight.Medium))
        p.drawText(
            QRectF(27, 0, rect.width() - 32, rect.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.title,
        )


class MiniSwatch(QAbstractButton):
    def __init__(self, color: str, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.color = color
        self.name = name
        self._hovered = False
        self._active = False
        self.setFixedSize(24, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"应用{name}")

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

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
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        base = QColor(self.color)
        p.setPen(QPen(QColor(theme.ACCENT) if self._active else QColor(theme.BORDER), 1.2 if self._active else 1))
        p.setBrush(base)
        p.drawRoundedRect(rect, 3, 3)
        if self._hovered or self._active:
            p.setPen(QPen(QColor(255, 255, 255, 210), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), 2, 2)


class ProjectCard(QFrame):
    """Quiet scene information block (deliberately not a decorative card)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(theme.px(56))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 6, 2, 0)
        layout.setSpacing(1)
        tag = QLabel("当前场景")
        tag.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(8.8)};")
        self.name = QLabel("薰衣草多肉")
        self.name.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(11.5)}; font-weight: 600;")
        self.meta = QLabel("6 个对象 · mm")
        self.meta.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(9)};")
        layout.addWidget(tag)
        layout.addWidget(self.name)
        layout.addWidget(self.meta)

    def set_data(self, name: str, count: int, unit: str) -> None:
        fm = QFontMetricsF(self.name.font())
        self.name.setText(fm.elidedText(name, Qt.TextElideMode.ElideRight, 248))
        self.meta.setText(f"{count} 个对象  ·  {unit}")

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawLine(0, 0, self.width(), 0)


# ---------------------------------------------------------------------------
# Side panel
# ---------------------------------------------------------------------------


class SidePanel(QWidget):
    object_selected = pyqtSignal(str, bool)
    visibility_toggled = pyqtSignal(str)
    primitive_requested = pyqtSignal(str)
    material_requested = pyqtSignal(str)
    transform_edit_started = pyqtSignal()
    transform_edited = pyqtSignal()
    transform_edit_finished = pyqtSignal()
    frame_requested = pyqtSignal(str)
    hide_requested = pyqtSignal()

    def __init__(self, scene: Scene, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.scene = scene
        self._unit = "mm"
        self._unit_factor = 1.0
        self._corner_radius = 12
        self._syncing = False
        self._sketch_active = False
        self._rows: dict[str, ObjectRow] = {}
        self._swatches: list[MaterialSwatch] = []
        self._mini_swatches: list[MiniSwatch] = []
        self._quick_section: QWidget | None = None
        self.setFixedWidth(theme.px(292))
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._build()
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 17, 16, 12)
        root.setSpacing(11)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(4)
        title_box = QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(0)
        title = QLabel("设计")
        title.setStyleSheet(
            f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(18)}; font-weight: 600;"
        )
        subtitle = QLabel("本地工作区")
        subtitle.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9)};")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch(1)
        self.more_btn = IconButton("more", size=28, icon_size=16, kind="ghost", tooltip="面板选项")
        self.more_btn.clicked.connect(self._show_more_menu)
        header.addWidget(self.more_btn)
        root.addLayout(header)

        self.tabs = SegmentedTabs(["场景", "图库", "材质"])
        self.tabs.tab_changed.connect(self._switch_tab)
        root.addWidget(self.tabs)

        self.search = SearchField("搜索对象")
        self.search.textChanged.connect(self._filter_objects)
        root.addWidget(self.search)

        self.stack = QStackedWidget()
        self.stack.setMinimumHeight(0)
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        root.addWidget(self.stack, 1)
        self._build_scene_tab()
        self._build_library_tab()
        self._build_materials_tab()

        root.addWidget(Separator(vertical=False))
        footer = QHBoxLayout()
        footer.setContentsMargins(1, 0, 2, 0)
        footer.setSpacing(5)
        self.footer_icon = QLabel()
        self.footer_icon.setPixmap(icons.make_icon("cloud", theme.FAINT, 12).pixmap(12, 12))
        footer.addWidget(self.footer_icon)
        footer_text = QLabel("CUT-MACKER  ·  本地项目")
        footer_text.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(9)};")
        footer.addWidget(footer_text)
        footer.addStretch(1)
        root.addLayout(footer)

    def _section_header(self, title: str, right: str = "") -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(2, 1, 2, 0)
        row.setSpacing(6)
        label = QLabel(title)
        label.setStyleSheet(
            f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)}; font-weight: 600;"
        )
        row.addWidget(label)
        if right:
            hint = QLabel(right)
            hint.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(9)};")
            row.addWidget(hint)
        row.addStretch(1)
        return holder

    def _build_scene_tab(self) -> None:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setStyleSheet(f"background: {theme.SURFACE};")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 1, 2, 0)
        layout.setSpacing(9)

        section = QHBoxLayout()
        section.setContentsMargins(2, 0, 2, 0)
        self.objects_label = QLabel("对象")
        self.objects_label.setStyleSheet(
            f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)}; font-weight: 600;"
        )
        section.addWidget(self.objects_label)
        self.count_label = QLabel("0")
        self.count_label.setStyleSheet(
            f"color: {theme.ACCENT_STRONG}; font-size: {theme.fs(8)}; font-weight: 700; background: {theme.ACCENT_SOFT}; "
            f"border-radius: 6px; padding: 1px 5px;"
        )
        section.addWidget(self.count_label)
        section.addStretch(1)
        add_btn = IconButton("plus", size=24, icon_size=14, kind="ghost", tooltip="添加对象")
        add_btn.clicked.connect(lambda: self._switch_tab(1))
        section.addWidget(add_btn)
        layout.addLayout(section)

        self.rows_host = QWidget()
        self.scene_rows = QVBoxLayout(self.rows_host)
        self.scene_rows.setContentsMargins(0, 0, 0, 0)
        self.scene_rows.setSpacing(1)
        layout.addWidget(self.rows_host)

        self.empty_label = QLabel("场景为空\n请从下方快速添加图元")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet(
            f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(10)}; line-height: 1.5; padding: 14px 0;"
        )
        self.empty_label.hide()
        layout.addWidget(self.empty_label)

        self.selection_hint = QFrame()
        self.selection_hint.setObjectName("SelectionHint")
        self.selection_hint.setStyleSheet(
            f"#SelectionHint {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 3px; }}"
        )
        hint_layout = QHBoxLayout(self.selection_hint)
        hint_layout.setContentsMargins(11, 9, 11, 9)
        hint_layout.setSpacing(8)
        hint_icon = QLabel()
        hint_icon.setPixmap(icons.make_icon("cursor", theme.ACCENT, 15).pixmap(15, 15))
        hint_layout.addWidget(hint_icon)
        self.hint_text = QLabel("选择一个对象以查看和编辑变换。")
        self.hint_text.setWordWrap(True)
        self.hint_text.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.2)};")
        hint_layout.addWidget(self.hint_text, 1)
        layout.addWidget(self.selection_hint)

        self.transform_card = TransformCard()
        self.transform_card.value_changed.connect(self._on_transform_value)
        self.transform_card.edit_started.connect(self.transform_edit_started)
        self.transform_card.edit_finished.connect(self.transform_edit_finished)
        self.transform_card.hide()
        layout.addWidget(self.transform_card)

        self.quick_header = self._section_header("快速添加")
        layout.addWidget(self.quick_header)
        self._quick_section = QWidget()
        quick_layout = QGridLayout(self._quick_section)
        quick_layout.setContentsMargins(0, 0, 0, 0)
        quick_layout.setHorizontalSpacing(7)
        quick_layout.setVerticalSpacing(7)
        quick_shapes = [
            ("box", "长方体"),
            ("cylinder", "圆柱"),
            ("sphere", "球体"),
            ("cone", "圆锥"),
            ("torus", "圆环"),
            ("pyramid", "棱锥"),
        ]
        for i, (kind, name) in enumerate(quick_shapes):
            tile = QuickTile(kind, name)
            tile.clicked.connect(lambda _checked=False, k=kind: self.primitive_requested.emit(k))
            quick_layout.addWidget(tile, i // 3, i % 3)
        layout.addWidget(self._quick_section)

        palette_header = QHBoxLayout()
        palette_header.setContentsMargins(2, 1, 2, 0)
        pal_title = QLabel("常用材质")
        pal_title.setStyleSheet(
            f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(8.5)}; font-weight: 700; letter-spacing: 1.1px;"
        )
        palette_header.addWidget(pal_title)
        palette_header.addStretch(1)
        browse = TextButton("全部", kind="transparent", font_size=9.2, height=20)
        browse.setFixedWidth(theme.px(46))
        browse.setToolTip("打开材质库")
        browse.clicked.connect(lambda: self._switch_tab(2))
        palette_header.addWidget(browse)
        layout.addLayout(palette_header)
        palette_row = QHBoxLayout()
        palette_row.setContentsMargins(1, 0, 1, 0)
        palette_row.setSpacing(5)
        for name, color in [
            ("淡紫", "#C9B7EC"),
            ("瓷白", "#EFE9F7"),
            ("鼠尾草绿", "#A9C0AC"),
            ("陶土", "#D9A18B"),
            ("藕粉", "#E4B8C9"),
            ("奶黄", "#E7D2A4"),
            ("石板灰", "#9B9AB3"),
        ]:
            sw = MiniSwatch(color, name)
            sw.clicked.connect(lambda _checked=False, c=color: self.material_requested.emit(c))
            self._mini_swatches.append(sw)
            palette_row.addWidget(sw)
        palette_row.addStretch(1)
        layout.addLayout(palette_row)

        self.project_card = ProjectCard()
        layout.addWidget(self.project_card)
        layout.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        self.scene_scroll = scroll
        self.stack.addWidget(page)

    def _build_library_tab(self) -> None:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        heading = QVBoxLayout()
        heading.setContentsMargins(2, 1, 0, 3)
        heading.setSpacing(1)
        h = QLabel("图元")
        h.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.fs(13)}; font-weight: 700;")
        sub = QLabel("点击图元，将其添加到原点。")
        sub.setStyleSheet(f"color: {theme.MUTED}; font-size: {theme.fs(9.2)};")
        heading.addWidget(h)
        heading.addWidget(sub)
        outer.addLayout(heading)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setStyleSheet(f"background: {theme.SURFACE};")
        grid = QGridLayout(content)
        grid.setContentsMargins(0, 2, 2, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        cards = [
            ("box", "长方体", "80 × 60 × 80 mm"),
            ("cylinder", "圆柱", "⌀70 × 60 mm"),
            ("sphere", "球体", "⌀76 mm"),
            ("cone", "圆锥", "⌀76 × 72 mm"),
            ("torus", "圆环", "⌀84 mm"),
            ("pyramid", "棱锥", "64 × 74 mm"),
        ]
        for i, (kind, title, subtitle) in enumerate(cards):
            card = LibraryCard(kind, title, subtitle)
            card.clicked.connect(lambda _checked=False, k=kind: self.primitive_requested.emit(k))
            grid.addWidget(card, i // 2, i % 2)
        grid.setRowStretch(3, 1)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        tip = QFrame()
        tip.setStyleSheet(f"QFrame {{ background: {theme.ACCENT_SOFT_2}; border: 1px solid {theme.BORDER}; border-radius: 10px; }}")
        tip_layout = QHBoxLayout(tip)
        tip_layout.setContentsMargins(10, 9, 10, 9)
        tip_layout.setSpacing(8)
        tip_icon = QLabel()
        tip_icon.setPixmap(icons.make_icon("sparkle", theme.ACCENT, 15).pixmap(15, 15))
        tip_layout.addWidget(tip_icon)
        tip_text = QLabel("提示：选中对象后，可从底部工具条选择移动、旋转或缩放。")
        tip_text.setWordWrap(True)
        tip_text.setStyleSheet(f"color: {theme.TEXT_SOFT}; font-size: {theme.fs(9.2)};")
        tip_layout.addWidget(tip_text, 1)
        outer.addWidget(tip)
        self.stack.addWidget(page)

    def _build_materials_tab(self) -> None:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        heading = QVBoxLayout()
        heading.setContentsMargins(2, 1, 0, 3)
        heading.setSpacing(1)
        h = QLabel("材质")
        h.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.fs(13)}; font-weight: 700;")
        sub = QLabel("柔和的哑光表面材质。")
        sub.setStyleSheet(f"color: {theme.MUTED}; font-size: {theme.fs(9.2)};")
        heading.addWidget(h)
        heading.addWidget(sub)
        outer.addLayout(heading)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setStyleSheet(f"background: {theme.SURFACE};")
        grid = QGridLayout(content)
        grid.setContentsMargins(0, 2, 2, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        materials = [
            ("淡紫", "#C9B7EC"),
            ("瓷白", "#EFE9F7"),
            ("鼠尾草绿", "#A9C0AC"),
            ("陶土", "#D9A18B"),
            ("藕粉", "#E4B8C9"),
            ("奶黄", "#E7D2A4"),
            ("石板灰", "#9B9AB3"),
            ("炭黑", "#5B5668"),
            ("薄荷", "#A6CEC0"),
            ("雾蓝", "#B4C8E8"),
        ]
        for i, (name, color) in enumerate(materials):
            swatch = MaterialSwatch(name, color)
            swatch.clicked.connect(lambda _checked=False, c=color: self.material_requested.emit(c))
            self._swatches.append(swatch)
            grid.addWidget(swatch, i // 2, i % 2)
        grid.setRowStretch(5, 1)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        note = QLabel("材质仅影响显示，不影响导出的几何。")
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {theme.FAINT}; font-size: {theme.fs(8.5)};")
        outer.addWidget(note)
        self.stack.addWidget(page)

    # ------------------------------------------------------------------
    def set_corner_radius(self, radius: int) -> None:
        self._corner_radius = max(0, int(radius))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = min(self._corner_radius, 32)
        if r > 0:
            path = QPainterPath()
            path.moveTo(0, 0)
            path.lineTo(self.width(), 0)
            path.lineTo(self.width(), self.height() - r)
            path.quadTo(self.width(), self.height(), self.width() - r, self.height())
            path.lineTo(0, self.height())
            path.lineTo(0, 0)
            path.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.SURFACE))
            p.drawPath(path)
        else:
            p.fillRect(self.rect(), QColor(theme.SURFACE))
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawLine(0, 0, 0, self.height())

    # ------------------------------------------------------------------
    def set_scene(self, scene: Scene) -> None:
        self.scene = scene
        self.refresh()

    def set_sketch_mode(self, active: bool) -> None:
        self._sketch_active = bool(active)
        if active:
            self._switch_tab(0)
            self.empty_label.setText("草图模式\n在视口底面绘制闭合轮廓，\n然后输入高度并拉伸为实体。")
            self.hint_text.setText("完成草图后可一键拉伸成实体。")
            self.selection_hint.show()
        else:
            self.empty_label.setText("场景为空\n请从下方快速添加图元")
            self.refresh()
        self.empty_label.setVisible(not self.scene.objects)

    def set_units(self, unit: str) -> None:
        if unit not in UNIT_FACTORS:
            return
        self._unit = unit
        self._unit_factor = UNIT_FACTORS[unit]
        self.transform_card.set_unit(unit)
        for row in self._rows.values():
            row.set_unit(self._unit_factor, unit)
        self.project_card.set_data(self.scene.name, len(self.scene.objects), self._unit)
        self.sync_properties()

    def _switch_tab(self, index: int) -> None:
        self.tabs.set_current(index, emit=False)
        self.stack.setCurrentIndex(index)
        self.search.setVisible(index == 0)
        if index == 2:
            self._sync_active_material()
        if index == 1:
            self.search.clearFocus()

    def show_materials(self) -> None:
        self._switch_tab(2)

    def _show_more_menu(self) -> None:
        from PyQt6.QtWidgets import QMenu

        menu = QMenu(self)
        act = menu.addAction("隐藏面板")
        act.triggered.connect(self.hide_requested)
        act = menu.addAction("显示对象列表")
        act.triggered.connect(lambda: self._switch_tab(0))
        menu.addSeparator()
        act = menu.addAction("键盘快捷键")
        act.triggered.connect(self._show_shortcuts)
        menu.exec(self.more_btn.mapToGlobal(self.more_btn.rect().bottomLeft()))

    def _show_shortcuts(self) -> None:
        from PyQt6.QtWidgets import QMessageBox

        QMessageBox.information(
            self,
            "快捷键",
            "V  选择\nM  移动\nR  旋转\nS  缩放\nF  适配全部\nG  显示网格\n"
            f"{'⌘' if sys.platform == 'darwin' else 'Ctrl'}D  复制\n"
            f"{'⌫' if sys.platform == 'darwin' else 'Del'}  删除\n"
            "方向键  微调所选对象\nEsc  结束当前工具",
        )

    # ------------------------------------------------------------------
    # Scene rows
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        if self._sketch_active:
            self.empty_label.setText("草图模式\n在视口底面绘制闭合轮廓，\n然后输入高度并拉伸为实体。")
        else:
            n_sketches = len(self.scene.sketches)
            if n_sketches:
                self.empty_label.setText(f"暂无实体\n画布上保留 {n_sketches} 个草图")
            else:
                self.empty_label.setText("场景为空\n请从下方快速添加图元")
        # Tear down old rows.
        for row in self._rows.values():
            row.setParent(None)
            row.deleteLater()
        self._rows.clear()
        while self.scene_rows.count():
            item = self.scene_rows.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        for obj in self.scene.objects:
            row = ObjectRow(obj, self._unit_factor, self._unit)
            row.selected.connect(self._on_row_selected)
            row.visibility_toggled.connect(self.visibility_toggled)
            row.frame_requested.connect(lambda _id: self.frame_requested.emit(_id))
            self._rows[obj.id] = row
            self.scene_rows.addWidget(row)

        self.count_label.setText(str(len(self.scene.objects)))
        self.empty_label.setVisible(not self.scene.objects)
        if not self.scene.objects and not self._sketch_active:
            self.hint_text.setText("画布为空，请先添加一个图元。")
        self.project_card.set_data(self.scene.name, len(self.scene.objects), self._unit)
        self._filter_objects(self.search.edit.text())
        self.sync_selection()
        self.sync_properties()
        self._sync_active_material()

    def sync_selection(self) -> None:
        selected_ids = self.scene.selected_ids
        for obj_id, row in self._rows.items():
            row.set_selected(obj_id in selected_ids)
        self.sync_properties()

    def sync_properties(self) -> None:
        selected = self.scene.selected
        single = selected[0] if len(selected) == 1 else None
        if single is None:
            self.transform_card.hide()
            if not self.scene.objects and self.scene.sketches:
                self.selection_hint.hide()
                return
            self.selection_hint.show()
            if len(selected) > 1:
                self.hint_text.setText(f"已选择 {len(selected)} 个对象。可使用底部工具条一起移动、旋转或缩放。")
            elif not self.scene.objects:
                self.hint_text.setText("画布为空，请先添加一个图元。")
            else:
                self.hint_text.setText("选择一个对象以查看和编辑变换。")
            return
        self.transform_card.show()
        self.selection_hint.hide()
        factor = self._unit_factor
        pos = single.position
        self._syncing = True
        try:
            self.transform_card.position.set_values((pos[0] / factor, pos[1] / factor, pos[2] / factor))
            self.transform_card.rotation.set_values(single.rotation)
            self.transform_card.scale.set_values(single.scale)
            size = single.mesh.size()
            self.transform_card.dims.setText(
                f"{fmt(size[0] * single.scale[0] / factor)} × "
                f"{fmt(size[1] * single.scale[1] / factor)} × "
                f"{fmt(size[2] * single.scale[2] / factor)} {self._unit}"
            )
        finally:
            self._syncing = False
        self._sync_active_material()

    def _on_row_selected(self, obj_id: str, additive: bool) -> None:
        obj = self.scene.find(obj_id)
        if not obj:
            return
        self.object_selected.emit(obj_id, additive)

    def _on_transform_value(self, group: str, axis: int, value: float) -> None:
        if self._syncing:
            return
        selected = self.scene.selected
        if len(selected) != 1:
            return
        obj = selected[0]
        if group == "position":
            pos = list(obj.position)
            pos[axis] = value * self._unit_factor
            obj.position = tuple(pos)  # type: ignore[assignment]
        elif group == "rotation":
            rot = list(obj.rotation)
            rot[axis] = value
            obj.rotation = tuple(rot)  # type: ignore[assignment]
        elif group == "scale":
            sc = list(obj.scale)
            sc[axis] = max(0.01, value)
            obj.scale = tuple(sc)  # type: ignore[assignment]
        self.scene.dirty = True
        size = obj.mesh.size()
        self.transform_card.dims.setText(
            f"{fmt(size[0] * obj.scale[0] / self._unit_factor)} × "
            f"{fmt(size[1] * obj.scale[1] / self._unit_factor)} × "
            f"{fmt(size[2] * obj.scale[2] / self._unit_factor)} {self._unit}"
        )
        self.transform_edited.emit()

    def _filter_objects(self, text: str) -> None:
        query = text.strip().lower()
        for obj in self.scene.objects:
            row = self._rows.get(obj.id)
            if row:
                row.setVisible(not query or query in obj.name.lower())

    def _sync_active_material(self) -> None:
        primary = self.scene.primary
        color = primary.color.upper() if primary else ""
        for swatch in self._swatches:
            swatch.set_active(swatch.color.upper() == color)
        for swatch in self._mini_swatches:
            swatch.set_active(swatch.color.upper() == color)

    def set_row_visibility_state(self, obj_id: str) -> None:
        row = self._rows.get(obj_id)
        if row:
            row.refresh_visibility()
