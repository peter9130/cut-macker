"""Compact in-canvas toolbar for the 2D sketch mode."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QDoubleValidator, QPainter, QPen
from PyQt6.QtWidgets import (
    QMenu,
    QButtonGroup,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from . import theme
from .widgets import IconButton, Separator, TextButton


class SketchToolbar(QFrame):
    tool_changed = pyqtSignal(str)
    extrude_requested = pyqtSignal()
    revolve_requested = pyqtSignal(str)
    loft_requested = pyqtSignal()
    exit_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedHeight(theme.px(42))
        self.setFixedWidth(theme.px(690))
        self._build()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(theme.px(9), theme.px(4), theme.px(7), theme.px(4))
        layout.setSpacing(theme.px(4))

        title = QLabel("草图")
        title.setStyleSheet(
            f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(11.5)}; font-weight: 600;"
        )
        layout.addWidget(title)
        plane = QLabel("底面 XZ")
        plane.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9)};")
        layout.addWidget(plane)
        layout.addWidget(self._sep())

        self._buttons: dict[str, IconButton] = {}
        group = QButtonGroup(self)
        group.setExclusive(True)
        for icon, tool, tip in [
            ("rect2d", "rectangle", "矩形：点击两个角点"),
            ("circle2d", "circle", "圆形：点击圆心，再点击半径"),
            ("polyline", "polyline", "折线：依次点击，双击或 Enter 完成"),
            ("polygon2d", "polygon", "正多边形：点击中心，再点击半径"),
        ]:
            btn = IconButton(icon, size=theme.px(29), icon_size=theme.px(17), tooltip=tip, checkable=True)
            btn.clicked.connect(lambda _checked=False, t=tool: self._choose_tool(t))
            layout.addWidget(btn)
            self._buttons[tool] = btn
            group.addButton(btn)
        self._buttons["rectangle"].setChecked(True)
        self._group = group
        layout.addWidget(self._sep())

        height_label = QLabel("高度")
        height_label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.2)};")
        layout.addWidget(height_label)

        self.height_spin = QDoubleSpinBox()
        self.height_spin.setDecimals(1)
        self.height_spin.setRange(0.5, 2000.0)
        self.height_spin.setValue(20.0)
        self.height_spin.setSuffix(" mm")
        self.height_spin.setFixedWidth(theme.px(96))
        self.height_spin.setFixedHeight(theme.px(27))
        self.height_spin.setToolTip("输入拉伸高度，或点击上下箭头调整（0.5–2000 mm）")
        self.height_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.UpDownArrows)
        self.height_spin.setStyleSheet(
            f"QDoubleSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 3px; "
            f"padding: 2px 6px; font-size: {theme.fs(10)}; }}"
            f"QDoubleSpinBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
        )
        layout.addWidget(self.height_spin)

        self.extrude_btn = QPushButton("拉伸为实体")
        self.extrude_btn.setFixedSize(theme.px(98), theme.px(27))
        self.extrude_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.extrude_btn.setEnabled(False)
        self.extrude_btn.setStyleSheet(
            f"QPushButton {{ background: {theme.ACCENT_STRONG}; color: white; border: none; border-radius: 3px; "
            f"font-size: {theme.fs(10)}; font-weight: 500; }}"
            f"QPushButton:hover {{ background: {theme.ACCENT_DARK}; }}"
            f"QPushButton:disabled {{ background: {theme.SURFACE_3}; color: {theme.FAINT}; }}"
        )
        self.extrude_btn.clicked.connect(self.extrude_requested)
        layout.addWidget(self.extrude_btn)

        self.revolve_btn = IconButton("revolve", size=theme.px(29), icon_size=theme.px(17), tooltip="旋转成型：绕 X / Z 轴 360°")
        self.revolve_btn.setEnabled(False)
        self.revolve_btn.clicked.connect(self._show_revolve_menu)
        self._revolve_menu = QMenu(self)
        for label, axis in (("绕 Z 轴旋转", "z"), ("绕 X 轴旋转", "x")):
            act = self._revolve_menu.addAction(label)
            act.triggered.connect(lambda _checked=False, a=axis: self.revolve_requested.emit(a))
        layout.addWidget(self.revolve_btn)
        self.loft_btn = IconButton("loft", size=theme.px(29), icon_size=theme.px(17), tooltip="放样：用最后两个闭合轮廓")
        self.loft_btn.setEnabled(False)
        self.loft_btn.clicked.connect(self.loft_requested)
        layout.addWidget(self.loft_btn)

        self.finish_btn = TextButton("完成", kind="soft", font_size=10, height=27)
        self.finish_btn.setFixedWidth(theme.px(50))
        self.finish_btn.clicked.connect(self.exit_requested)
        layout.addWidget(self.finish_btn)

    def _sep(self) -> Separator:
        sep = Separator()
        sep.setFixedHeight(theme.px(20))
        return sep

    def _choose_tool(self, tool: str) -> None:
        self.tool_changed.emit(tool)

    def set_tool(self, tool: str) -> None:
        if tool in self._buttons:
            self._buttons[tool].setChecked(True)

    def set_profiles_ready(self, ready: bool) -> None:
        self.extrude_btn.setEnabled(ready)
        self.revolve_btn.setEnabled(ready)
        self.loft_btn.setEnabled(ready)

    def _show_revolve_menu(self) -> None:
        self._revolve_menu.exec(
            self.revolve_btn.mapToGlobal(self.revolve_btn.rect().bottomLeft())
        )

    def height_mm(self) -> float:
        # Commit any in-progress keyboard edit before the button click reads it.
        self.height_spin.interpretText()
        return float(self.height_spin.value())

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 4, 4)
