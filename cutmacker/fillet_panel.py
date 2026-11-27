"""Floating Fillet command panel."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QKeySequence, QPainter, QPen, QShortcut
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

UNIT_FACTORS = {"mm": 1.0, "cm": 10.0, "in": 25.4}


def _fmt(value: float, decimals: int = 2) -> str:
    return f"{value:.{decimals}f}".rstrip("0").rstrip(".")


class FilletPanel(QFrame):
    radius_changed = pyqtSignal(float)
    apply_requested = pyqtSignal()
    cancel_requested = pyqtSignal()

    def __init__(
        self,
        object_name: str,
        max_radius_mm: float,
        initial_radius_mm: float,
        unit: str = "mm",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.unit = unit if unit in UNIT_FACTORS else "mm"
        self.unit_factor = UNIT_FACTORS[self.unit]
        self.max_radius_mm = max(0.1, max_radius_mm)
        self._updating = False
        self.setFixedSize(theme.px(360), theme.px(184))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._build(object_name, initial_radius_mm)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(48, 32, 78, 45))
        self.setGraphicsEffect(shadow)
        self._cancel_shortcut = QShortcut(QKeySequence("Escape"), self)
        self._cancel_shortcut.activated.connect(self.cancel_requested.emit)
        self._apply_shortcut = QShortcut(QKeySequence("Return"), self)
        self._apply_shortcut.activated.connect(self.apply_requested.emit)

    # ------------------------------------------------------------------
    def _build(self, object_name: str, initial_radius_mm: float) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 13)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(9)
        badge = QLabel()
        badge.setFixedSize(theme.px(28), theme.px(28))
        badge.setPixmap(icons.make_icon("fillet", theme.ACCENT_STRONG, 18).pixmap(18, 18))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("圆角")
        title.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(13)}; font-weight: 600;")
        fm = QFontMetricsF(theme.font(10))
        subtext = fm.elidedText(object_name, Qt.TextElideMode.ElideRight, 220)
        subtitle = QLabel(subtext)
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
        row.setContentsMargins(1, 0, 1, 0)
        row.setSpacing(8)
        label = QLabel("半径")
        label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)}; font-weight: 600;")
        row.addWidget(label)
        row.addStretch(1)
        self.max_label = QLabel(f"最大 {_fmt(self.max_radius_mm / self.unit_factor, 1)} {self.unit}")
        self.max_label.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.4)};")
        row.addWidget(self.max_label)
        layout.addLayout(row)

        control = QHBoxLayout()
        control.setSpacing(10)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setSingleStep(5)
        self.slider.setPageStep(50)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider.setStyleSheet(
            f"""
            QSlider::groove:horizontal {{ height: 4px; background: {theme.SURFACE_3}; border-radius: 2px; }}
            QSlider::sub-page:horizontal {{ background: {theme.ACCENT}; border-radius: 2px; }}
            QSlider::add-page:horizontal {{ background: {theme.SURFACE_3}; border-radius: 2px; }}
            QSlider::handle:horizontal {{ width: 15px; height: 15px; margin: -6px 0;
                border-radius: 8px; background: white; border: 2px solid {theme.ACCENT}; }}
            QSlider::handle:horizontal:hover {{ border-color: {theme.ACCENT_STRONG}; }}
            """
        )
        control.addWidget(self.slider, 1)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(2 if self.unit != "mm" else 1)
        self.spin.setRange(0.0, self.max_radius_mm / self.unit_factor)
        self.spin.setSingleStep(0.5 if self.unit == "mm" else 0.1)
        self.spin.setSuffix(f" {self.unit}")
        self.spin.setFixedWidth(theme.px(94))
        self.spin.setFixedHeight(theme.px(29))
        self.spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.spin.setStyleSheet(
            f"QDoubleSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 8px; padding: 3px 7px; font-size: {theme.fs(10)}; }}"
            f"QDoubleSpinBox:focus {{ background: white; border: 1px solid {theme.ACCENT_LINE}; }}"
            f"QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}"
        )
        control.addWidget(self.spin)
        layout.addLayout(control)

        note = QLabel("实时预览 · 作用于该实体的全部锐边")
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
        apply_btn.clicked.connect(self.apply_requested)
        footer.addWidget(apply_btn)
        layout.addLayout(footer)

        self.slider.valueChanged.connect(self._slider_changed)
        self.spin.valueChanged.connect(self._spin_changed)
        self.set_radius_mm(initial_radius_mm)

    # ------------------------------------------------------------------
    def set_radius_mm(self, radius_mm: float) -> None:
        radius_mm = max(0.0, min(radius_mm, self.max_radius_mm))
        self._updating = True
        try:
            self.spin.setValue(radius_mm / self.unit_factor)
            self.slider.setValue(int(round(radius_mm / self.max_radius_mm * 1000)))
        finally:
            self._updating = False

    def radius_mm(self) -> float:
        return self.spin.value() * self.unit_factor

    def _slider_changed(self, value: int) -> None:
        if self._updating:
            return
        radius = self.max_radius_mm * value / 1000.0
        self._updating = True
        try:
            self.spin.setValue(radius / self.unit_factor)
        finally:
            self._updating = False
        self.radius_changed.emit(radius)

    def _spin_changed(self, value: float) -> None:
        if self._updating:
            return
        radius = value * self.unit_factor
        self._updating = True
        try:
            self.slider.setValue(int(round(radius / self.max_radius_mm * 1000)))
        finally:
            self._updating = False
        self.radius_changed.emit(radius)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 250))
        p.drawRoundedRect(rect, 6, 6)
