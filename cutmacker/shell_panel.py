"""Floating Shell command panel."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetricsF, QKeySequence, QPainter, QPen, QShortcut
from PyQt6.QtWidgets import (
    QDoubleSpinBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .widgets import IconButton, TextButton


def _fmt(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


class ShellPanel(QFrame):
    apply_requested = pyqtSignal(float)
    cancel_requested = pyqtSignal()

    def __init__(
        self,
        object_name: str,
        default_thickness: float,
        max_thickness: float,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.max_thickness = max(0.6, float(max_thickness))
        self._updating = False
        self.setFixedSize(theme.px(360), theme.px(190))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._build(object_name, default_thickness)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(48, 32, 78, 45))
        self.setGraphicsEffect(shadow)
        self._esc = QShortcut(QKeySequence("Escape"), self)
        self._esc.activated.connect(self.cancel_requested.emit)
        self._enter = QShortcut(QKeySequence("Return"), self)
        self._enter.activated.connect(self._apply)

    def _build(self, object_name: str, default_thickness: float) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 13)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(9)
        badge = QLabel()
        badge.setFixedSize(theme.px(28), theme.px(28))
        badge.setPixmap(icons.make_icon("shell", theme.ACCENT_STRONG, 18).pixmap(18, 18))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("抽壳")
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

        top = QHBoxLayout()
        label = QLabel("壁厚")
        label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)}; font-weight: 600;")
        top.addWidget(label)
        top.addStretch(1)
        max_label = QLabel(f"最大 {_fmt(self.max_thickness)} mm")
        max_label.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.4)};")
        top.addWidget(max_label)
        layout.addLayout(top)

        control = QHBoxLayout()
        control.setSpacing(10)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider.setStyleSheet(
            f"QSlider::groove:horizontal {{ height: 4px; background: {theme.SURFACE_3}; border-radius: 2px; }}"
            f"QSlider::sub-page:horizontal {{ background: {theme.ACCENT}; border-radius: 2px; }}"
            f"QSlider::add-page:horizontal {{ background: {theme.SURFACE_3}; border-radius: 2px; }}"
            f"QSlider::handle:horizontal {{ width: 15px; height: 15px; margin: -6px 0; "
            f"border-radius: 8px; background: white; border: 2px solid {theme.ACCENT}; }}"
        )
        control.addWidget(self.slider, 1)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(1)
        self.spin.setRange(0.5, self.max_thickness)
        self.spin.setValue(min(default_thickness, self.max_thickness))
        self.spin.setSuffix(" mm")
        self.spin.setFixedWidth(theme.px(94))
        self.spin.setFixedHeight(theme.px(29))
        self.spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.spin.setStyleSheet(
            f"QDoubleSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 8px; padding: 3px 7px; font-size: {theme.fs(10)}; }}"
            f"QDoubleSpinBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
        )
        control.addWidget(self.spin)
        layout.addLayout(control)

        note = QLabel("移除顶面 · 向内抽壳；只支持长方体与圆柱")
        note.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(9)};")
        layout.addWidget(note)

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
        apply_btn.clicked.connect(self._apply)
        footer.addWidget(apply_btn)
        layout.addLayout(footer)

        self.slider.valueChanged.connect(self._slider_changed)
        self.spin.valueChanged.connect(self._spin_changed)
        self._sync_slider()

    def _sync_slider(self) -> None:
        self._updating = True
        try:
            self.slider.setValue(int(round(self.spin.value() / self.max_thickness * 1000)))
        finally:
            self._updating = False

    def _slider_changed(self, value: int) -> None:
        if self._updating:
            return
        self._updating = True
        try:
            self.spin.setValue(max(0.5, self.max_thickness * value / 1000.0))
        finally:
            self._updating = False

    def _spin_changed(self, _value: float) -> None:
        if self._updating:
            return
        self._sync_slider()

    def _apply(self) -> None:
        self.spin.interpretText()
        self.apply_requested.emit(float(self.spin.value()))

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 6, 6)
