"""Floating panels for the hole and sweep features.

Both panels are small forms: the geometry work happens in ``cutmacker.build`` and
this module only collects numbers and emits them.
"""

from __future__ import annotations

import math

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetricsF, QKeySequence, QPainter, QPen, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .widgets import IconButton, TextButton

_SPIN_STYLE = (
    f"QDoubleSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
    f"border-radius: 8px; padding: 3px 7px; font-size: {theme.fs(10)}; }}"
    f"QDoubleSpinBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
    f"QDoubleSpinBox:disabled {{ color: {theme.FAINT}; }}"
)

_COMBO_STYLE = (
    f"QComboBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 8px; "
    f"padding: 3px 9px; font-size: {theme.fs(10)}; }}"
    f"QComboBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
    f"QComboBox::drop-down {{ border: none; width: 18px; }}"
)


class _FeaturePanel(QFrame):
    """Shared chrome: header with icon, title, subtitle and a footer."""

    cancel_requested = pyqtSignal()

    def __init__(self, title: str, subtitle: str, icon: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 13)
        self.body.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(9)
        badge = QLabel()
        badge.setFixedSize(theme.px(28), theme.px(28))
        badge.setPixmap(icons.make_icon(icon, theme.ACCENT_STRONG, 18).pixmap(18, 18))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)

        text_box = QVBoxLayout()
        text_box.setSpacing(0)
        name = QLabel(title)
        name.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(13)}; font-weight: 600;")
        sub = QLabel(QFontMetricsF(theme.font(10)).elidedText(subtitle, Qt.TextElideMode.ElideRight, 230))
        sub.setToolTip(subtitle)
        sub.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        text_box.addWidget(name)
        text_box.addWidget(sub)
        header.addLayout(text_box, 1)

        close = IconButton("close", size=theme.px(26), icon_size=theme.px(13), kind="ghost", tooltip="取消")
        close.clicked.connect(self.cancel_requested)
        header.addWidget(close)
        self.body.addLayout(header)

        divider = QWidget()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background: {theme.BORDER};")
        self.body.addWidget(divider)

        self.footer = QHBoxLayout()
        self.footer.setSpacing(7)
        self.footer.addStretch(1)
        cancel = TextButton("取消", kind="soft", font_size=10, height=28)
        cancel.setFixedWidth(theme.px(64))
        cancel.clicked.connect(self.cancel_requested)
        self.footer.addWidget(cancel)
        self.apply_button = QPushButton("应用")
        self.apply_button.setFixedSize(theme.px(70), theme.px(28))
        self.apply_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_button.setStyleSheet(
            f"QPushButton {{ background: {theme.ACCENT_STRONG}; color: white; border: none; border-radius: 4px; "
            f"font-size: {theme.fs(10.5)}; font-weight: 500; }}"
            f"QPushButton:hover {{ background: {theme.ACCENT_DARK}; }}"
            f"QPushButton:pressed {{ background: #4C328C; }}"
        )
        self.footer.addWidget(self.apply_button)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(48, 32, 78, 45))
        self.setGraphicsEffect(shadow)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.cancel_requested)

    # -- helpers -------------------------------------------------------
    def _row(self, label: str, widget: QWidget, hint: str = "") -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        text = QLabel(label)
        text.setMinimumWidth(theme.px(86))
        text.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        row.addWidget(text)
        row.addWidget(widget, 1)
        if hint:
            note = QLabel(hint)
            note.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.6)};")
            row.addWidget(note)
        return row

    def _spin(self, lo: float, hi: float, value: float, decimals: int = 1, step: float = 1.0, suffix: str = " mm") -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setDecimals(decimals)
        spin.setRange(lo, hi)
        spin.setSingleStep(step)
        spin.setValue(value)
        spin.setSuffix(suffix)
        spin.setFixedHeight(theme.px(28))
        spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        spin.setStyleSheet(_SPIN_STYLE)
        return spin

    def _combo(self, options: list[str]) -> QComboBox:
        combo = QComboBox()
        combo.addItems(options)
        combo.setFixedHeight(theme.px(28))
        combo.setStyleSheet(_COMBO_STYLE)
        return combo

    def _finish(self, note: str) -> None:
        self.body.addStretch(1)
        hint = QLabel(note)
        hint.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(9)};")
        hint.setWordWrap(True)
        self.body.addWidget(hint)
        apply_row = QHBoxLayout()
        apply_row.addStretch(1)
        apply_row.addLayout(self.footer)
        self.body.addLayout(apply_row)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 6, 6)


class HolePanel(_FeaturePanel):
    """Hole / counterbore / thread parameters for the selected solid."""

    apply_requested = pyqtSignal(dict)

    def __init__(self, object_name: str, thickness: float, parent: QWidget | None = None) -> None:
        super().__init__("打孔", object_name, "hole", parent)
        self.setFixedSize(theme.px(400), theme.px(378))

        self.diameter = self._spin(0.5, 200.0, 8.0, 2, 0.5)
        self.depth = self._spin(0.0, 500.0, 0.0, 1, 1.0, " mm（0=通孔）")
        self.sink = self._combo(["无沉头", "柱形沉头", "锥形沉头"])
        self.sink_diameter = self._spin(0.0, 300.0, 0.0, 1, 1.0)
        self.sink_depth = self._spin(0.0, 200.0, 0.0, 1, 1.0)
        self.thread_pitch = self._spin(0.0, 10.0, 0.0, 2, 0.25, " mm（0=无螺纹）")
        self.offset_x = self._spin(-500.0, 500.0, 0.0, 1, 1.0)
        self.offset_z = self._spin(-500.0, 500.0, 0.0, 1, 1.0)

        self.body.addLayout(self._row("直径", self.diameter))
        self.body.addLayout(self._row("深度", self.depth, f"实体厚 {thickness:.1f} mm"))
        self.body.addLayout(self._row("沉头", self.sink))
        self.body.addLayout(self._row("沉头直径", self.sink_diameter))
        self.body.addLayout(self._row("沉头深度", self.sink_depth))
        self.body.addLayout(self._row("螺纹螺距", self.thread_pitch))
        self.body.addLayout(self._row("X 偏移", self.offset_x))
        self.body.addLayout(self._row("Z 偏移", self.offset_z))
        self._finish("从顶面向下钻孔；沉头与螺纹可组合（螺纹按螺距近似生成）")

        self.sink_diameter.setEnabled(False)
        self.sink_depth.setEnabled(False)
        self.sink.currentIndexChanged.connect(self._sink_changed)
        self.apply_button.clicked.connect(self._apply)

    def _sink_changed(self, index: int) -> None:
        enabled = index > 0
        self.sink_diameter.setEnabled(enabled)
        self.sink_depth.setEnabled(enabled)
        if enabled:
            hole = self.diameter.value()
            if self.sink_diameter.value() <= hole:
                self.sink_diameter.setValue(round(hole * 1.8, 1))
            if self.sink_depth.value() <= 0:
                self.sink_depth.setValue(3.0)

    def options(self) -> dict:
        sink = ["", "counterbore", "countersink"][self.sink.currentIndex()]
        return {
            "diameter": float(self.diameter.value()),
            "depth": float(self.depth.value()),
            "sink": sink,
            "sink_diameter": float(self.sink_diameter.value()),
            "sink_depth": float(self.sink_depth.value()),
            "thread_pitch": float(self.thread_pitch.value()),
            "x": float(self.offset_x.value()),
            "z": float(self.offset_z.value()),
        }

    def _apply(self) -> None:
        for spin in (self.diameter, self.depth, self.sink_diameter, self.sink_depth, self.thread_pitch):
            spin.interpretText()
        self.apply_requested.emit(self.options())


class SweepPanel(_FeaturePanel):
    """Sweep a sketch profile along a straight / arc / helix path."""

    apply_requested = pyqtSignal(dict)

    def __init__(self, profile_label: str, parent: QWidget | None = None) -> None:
        super().__init__("扫掠", profile_label, "sweep", parent)
        self.setFixedSize(theme.px(400), theme.px(352))

        self.kind = self._combo(["直线路径", "圆弧路径", "螺旋路径"])
        self.length = self._spin(1.0, 1000.0, 60.0, 1, 5.0)
        self.radius = self._spin(1.0, 500.0, 40.0, 1, 5.0, " mm 半径")
        self.angle = self._spin(5.0, 350.0, 180.0, 0, 15.0, "°")
        self.pitch = self._spin(1.0, 300.0, 15.0, 1, 1.0, " mm 螺距")
        self.turns = self._spin(0.5, 40.0, 3.0, 1, 0.5, " 圈")
        self.steps = self._spin(8.0, 240.0, 48.0, 0, 8.0, " 段")

        self.body.addLayout(self._row("路径", self.kind))
        self.body.addLayout(self._row("长度/高度", self.length))
        self.body.addLayout(self._row("圆弧半径", self.radius))
        self.body.addLayout(self._row("圆弧角度", self.angle))
        self.body.addLayout(self._row("螺旋螺距", self.pitch))
        self.body.addLayout(self._row("螺旋圈数", self.turns))
        self.body.addLayout(self._row("采样段数", self.steps))
        self._finish("剖面取自选中草图的第一段闭合轮廓；没有选中草图时用 20×20 正方形")

        self.kind.currentIndexChanged.connect(self._kind_changed)
        self._kind_changed(0)
        self.apply_button.clicked.connect(self._apply)

    def _kind_changed(self, index: int) -> None:
        self.length.setEnabled(index == 0)
        self.radius.setEnabled(index == 1)
        self.angle.setEnabled(index == 1)
        self.pitch.setEnabled(index == 2)
        self.turns.setEnabled(index == 2)

    def path_points(self) -> list[tuple[float, float, float]]:
        index = self.kind.currentIndex()
        steps = max(8, int(self.steps.value()))
        if index == 0:
            height = float(self.length.value())
            return [(0.0, 0.0, 0.0), (0.0, height, 0.0)]
        if index == 1:
            radius = float(self.radius.value())
            sweep_angle = math.radians(float(self.angle.value()))
            count = max(8, steps)
            return [
                (
                    radius * (1.0 - math.cos(sweep_angle * i / count)),
                    radius * math.sin(sweep_angle * i / count),
                    0.0,
                )
                for i in range(count + 1)
            ]
        radius = float(self.radius.value())
        pitch = float(self.pitch.value())
        turns = float(self.turns.value())
        count = max(12, steps * 2)
        return [
            (
                radius * math.cos(2 * math.pi * turns * i / count),
                pitch * i / count,
                radius * math.sin(2 * math.pi * turns * i / count),
            )
            for i in range(count + 1)
        ]

    def options(self) -> dict:
        for spin in (self.length, self.radius, self.angle, self.pitch, self.turns, self.steps):
            spin.interpretText()
        return {
            "path": self.path_points(),
            "steps": max(8, int(self.steps.value())),
            "closed_path": False,
        }

    def _apply(self) -> None:
        self.apply_requested.emit(self.options())
