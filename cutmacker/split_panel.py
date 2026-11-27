"""Floating Split command panel."""

from __future__ import annotations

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


class SplitPanel(QFrame):
    apply_requested = pyqtSignal(int, float)
    cancel_requested = pyqtSignal()

    def __init__(
        self,
        object_name: str,
        half_extent: float,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.half_extent = max(0.6, float(half_extent))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(theme.px(360), theme.px(214))
        self._build(object_name)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(48, 32, 78, 45))
        self.setGraphicsEffect(shadow)
        esc = QShortcut(QKeySequence("Escape"), self)
        esc.activated.connect(self.cancel_requested.emit)
        enter = QShortcut(QKeySequence("Return"), self)
        enter.activated.connect(self._apply)

    def _build(self, object_name: str) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 13)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(9)
        badge = QLabel()
        badge.setFixedSize(theme.px(28), theme.px(28))
        badge.setPixmap(icons.make_icon("split", theme.ACCENT_STRONG, 18).pixmap(18, 18))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("分割")
        title.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(13)}; font-weight: 600;")
        fm = QFontMetricsF(theme.font(10))
        subtitle = QLabel(fm.elidedText(object_name, Qt.TextElideMode.ElideRight, 220))
        subtitle.setToolTip(object_name)
        subtitle.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box, 1)
        close = IconButton("close", size=theme.px(26), icon_size=theme.px(13), kind="ghost", tooltip="取消")
        close.clicked.connect(self.cancel_requested)
        header.addWidget(close)
        layout.addLayout(header)

        divider = QWidget()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background: {theme.BORDER};")
        layout.addWidget(divider)

        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel("切面")
        label.setFixedWidth(theme.px(48))
        label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        row.addWidget(label)
        self.axis_combo = QComboBox()
        self.axis_combo.addItem("X 平面（左右）", 0)
        self.axis_combo.addItem("Y 平面（上下）", 1)
        self.axis_combo.addItem("Z 平面（前后）", 2)
        self.axis_combo.setFixedHeight(theme.px(28))
        self.axis_combo.setStyleSheet(
            f"QComboBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 4px; "
            f"padding: 2px 7px; font-size: {theme.fs(10.5)}; color: {theme.TEXT}; }}"
            f"QComboBox:focus {{ border-color: {theme.ACCENT_LINE}; }}"
            f"QComboBox QAbstractItemView {{ background: white; border: 1px solid {theme.BORDER}; "
            f"selection-background-color: {theme.ACCENT_SOFT}; selection-color: {theme.TEXT}; }}"
        )
        row.addWidget(self.axis_combo, 1)
        layout.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        label2 = QLabel("偏移")
        label2.setFixedWidth(theme.px(48))
        label2.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        row2.addWidget(label2)
        self.offset = QDoubleSpinBox()
        self.offset.setRange(-self.half_extent, self.half_extent)
        self.offset.setDecimals(1)
        self.offset.setValue(0.0)
        self.offset.setSuffix(" mm")
        self.offset.setFixedHeight(theme.px(28))
        self.offset.setStyleSheet(
            f"QDoubleSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 4px; padding: 2px 7px; font-size: {theme.fs(10)}; }}"
            f"QDoubleSpinBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
        )
        row2.addWidget(self.offset, 1)
        layout.addLayout(row2)

        note = QLabel("以实体中心为 0，沿坐标轴平移切面。")
        note.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(9)};")
        layout.addWidget(note)
        layout.addStretch(1)

        footer = QHBoxLayout()
        footer.setSpacing(7)
        footer.addStretch(1)
        cancel = TextButton("取消", kind="soft", font_size=10, height=28)
        cancel.setFixedWidth(theme.px(64))
        cancel.clicked.connect(self.cancel_requested)
        footer.addWidget(cancel)
        apply_btn = QPushButton("分割")
        apply_btn.setFixedSize(theme.px(70), theme.px(28))
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.setStyleSheet(
            f"QPushButton {{ background: {theme.ACCENT_STRONG}; color: white; border: none; border-radius: 4px; "
            f"font-size: {theme.fs(10.5)}; font-weight: 500; }}"
            f"QPushButton:hover {{ background: {theme.ACCENT_DARK}; }}"
            f"QPushButton:pressed {{ background: #4C328C; }}"
        )
        apply_btn.clicked.connect(self._apply)
        footer.addWidget(apply_btn)
        layout.addLayout(footer)

    def _apply(self) -> None:
        self.offset.interpretText()
        self.apply_requested.emit(int(self.axis_combo.currentData()), float(self.offset.value()))

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 6, 6)
