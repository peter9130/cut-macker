"""Floating Pattern command panel (rectangular, circular, mirror)."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .widgets import IconButton, TextButton


def _spin_style() -> str:
    return (
        f"QDoubleSpinBox, QSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
        f"border-radius: 4px; padding: 3px 7px; font-size: {theme.fs(10)}; }}"
        f"QDoubleSpinBox:focus, QSpinBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
    )


class PatternPanel(QFrame):
    apply_requested = pyqtSignal(dict)
    cancel_requested = pyqtSignal()

    def __init__(
        self,
        selection_count: int,
        center_x: float = 0.0,
        center_z: float = 0.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(theme.px(386), theme.px(312))
        self._build(selection_count, center_x, center_z)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(48, 32, 78, 45))
        self.setGraphicsEffect(shadow)
        self._cancel = QShortcut(QKeySequence("Escape"), self)
        self._cancel.activated.connect(self.cancel_requested.emit)
        self._apply = QShortcut(QKeySequence("Return"), self)
        self._apply.activated.connect(self._emit_apply)

    # ------------------------------------------------------------------
    def _build(self, selection_count: int, center_x: float, center_z: float) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 13)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(9)
        badge = QLabel()
        badge.setFixedSize(theme.px(28), theme.px(28))
        badge.setPixmap(icons.make_icon("pattern", theme.ACCENT_STRONG, 18).pixmap(18, 18))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("图案")
        title.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(13)}; font-weight: 600;")
        sub = QLabel(f"复制选中的 {selection_count} 个对象")
        sub.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box, 1)
        close = IconButton("close", size=theme.px(26), icon_size=theme.px(13), kind="ghost", tooltip="取消")
        close.clicked.connect(self.cancel_requested)
        header.addWidget(close)
        layout.addLayout(header)

        divider = QWidget()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background: {theme.BORDER};")
        layout.addWidget(divider)

        self.type_combo = QComboBox()
        self.type_combo.addItem("矩形阵列", "rect")
        self.type_combo.addItem("圆周阵列", "circular")
        self.type_combo.addItem("镜像", "mirror")
        self.type_combo.setFixedHeight(theme.px(28))
        self.type_combo.setStyleSheet(
            f"QComboBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 4px; "
            f"padding: 2px 7px; font-size: {theme.fs(10.5)}; color: {theme.TEXT}; }}"
            f"QComboBox:focus {{ border-color: {theme.ACCENT_LINE}; }}"
            f"QComboBox QAbstractItemView {{ background: white; border: 1px solid {theme.BORDER}; "
            f"selection-background-color: {theme.ACCENT_SOFT}; selection-color: {theme.TEXT}; }}"
        )
        layout.addWidget(self.type_combo)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_rect_page())
        self.stack.addWidget(self._build_circular_page(center_x, center_z))
        self.stack.addWidget(self._build_mirror_page())
        layout.addWidget(self.stack)

        self.note = QLabel("间距以 mm 为单位；原对象会被保留。")
        self.note.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.8)};")
        layout.addWidget(self.note)

        footer = QHBoxLayout()
        footer.setSpacing(7)
        footer.addStretch(1)
        cancel = TextButton("取消", kind="soft", font_size=10, height=28)
        cancel.setFixedWidth(theme.px(64))
        cancel.clicked.connect(self.cancel_requested)
        footer.addWidget(cancel)
        apply_btn = QPushButton("应用")
        apply_btn.setFixedSize(theme.px(70), theme.px(28))
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.setStyleSheet(
            f"QPushButton {{ background: {theme.ACCENT_STRONG}; color: white; border: none; border-radius: 4px; "
            f"font-size: {theme.fs(10.5)}; font-weight: 500; }}"
            f"QPushButton:hover {{ background: {theme.ACCENT_DARK}; }}"
            f"QPushButton:pressed {{ background: #4C328C; }}"
        )
        apply_btn.clicked.connect(self._emit_apply)
        footer.addWidget(apply_btn)
        layout.addLayout(footer)

        self.type_combo.currentIndexChanged.connect(self._type_changed)
        self._type_changed(0)

    def _field_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setFixedWidth(theme.px(78))
        label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        return label

    def _spin(self, low: float, high: float, value: float, suffix: str = " mm") -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(low, high)
        spin.setDecimals(1)
        spin.setValue(value)
        spin.setSuffix(suffix)
        spin.setFixedHeight(theme.px(27))
        spin.setStyleSheet(_spin_style())
        return spin

    def _count(self, low: int, high: int, value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setValue(value)
        spin.setFixedHeight(theme.px(27))
        spin.setStyleSheet(_spin_style())
        return spin

    def _row(self, label: str, widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field_label(label))
        row.addWidget(widget, 1)
        return row

    def _build_rect_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.rect_x_count = self._count(1, 30, 2)
        self.rect_z_count = self._count(1, 30, 2)
        self.rect_x_space = self._spin(1.0, 5000.0, 30.0)
        self.rect_z_space = self._spin(1.0, 5000.0, 30.0)
        layout.addLayout(self._row("X 数量", self.rect_x_count))
        layout.addLayout(self._row("Z 数量", self.rect_z_count))
        layout.addLayout(self._row("X 间距", self.rect_x_space))
        layout.addLayout(self._row("Z 间距", self.rect_z_space))
        layout.addStretch(1)
        return page

    def _build_circular_page(self, center_x: float, center_z: float) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.circ_count = self._count(2, 72, 6)
        self.circ_angle = self._spin(5.0, 360.0, 360.0, "°")
        self.circ_center_x = self._spin(-100000.0, 100000.0, center_x)
        self.circ_center_z = self._spin(-100000.0, 100000.0, center_z)
        layout.addLayout(self._row("数量", self.circ_count))
        layout.addLayout(self._row("总角度", self.circ_angle))
        layout.addLayout(self._row("中心 X", self.circ_center_x))
        layout.addLayout(self._row("中心 Z", self.circ_center_z))
        layout.addStretch(1)
        return page

    def _build_mirror_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.mirror_axis = QComboBox()
        self.mirror_axis.addItem("左右镜像 · X = 0", "x")
        self.mirror_axis.addItem("前后镜像 · Z = 0", "z")
        self.mirror_axis.setFixedHeight(theme.px(28))
        self.mirror_axis.setStyleSheet(self.type_combo.styleSheet())
        layout.addLayout(self._row("镜像面", self.mirror_axis))
        note = QLabel("以世界原点平面镜像，生成一份反向副本。")
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.2)};")
        layout.addWidget(note)
        layout.addStretch(1)
        return page

    def _type_changed(self, index: int) -> None:
        self.stack.setCurrentIndex(max(0, min(2, index)))
        if index == 0:
            self.note.setText("间距以 mm 为单位；原对象会被保留。")
        elif index == 1:
            self.note.setText("以选择中心为默认旋转轴，可在 X/Z 中心处修改。")
        else:
            self.note.setText("镜像副本会烘焙为独立网格，可继续移动和缩放。")

    def _emit_apply(self) -> None:
        self.apply_requested.emit(self.options())

    def options(self) -> dict:
        kind = self.type_combo.currentData()
        if kind == "rect":
            return {
                "kind": "rect",
                "count_x": self.rect_x_count.value(),
                "count_z": self.rect_z_count.value(),
                "spacing_x": self.rect_x_space.value(),
                "spacing_z": self.rect_z_space.value(),
            }
        if kind == "circular":
            return {
                "kind": "circular",
                "count": self.circ_count.value(),
                "angle": self.circ_angle.value(),
                "center_x": self.circ_center_x.value(),
                "center_z": self.circ_center_z.value(),
            }
        return {"kind": "mirror", "axis": self.mirror_axis.currentData()}

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 6, 6)
