"""Floating Press/Pull command panel."""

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
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .widgets import IconButton, TextButton


class PullPanel(QFrame):
    apply_requested = pyqtSignal(float)
    cancel_requested = pyqtSignal()

    def __init__(
        self,
        object_name: str,
        current_height: float,
        max_out: float,
        max_in: float,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(theme.px(360), theme.px(204))
        self._build(object_name, current_height, max_out, max_in)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(48, 32, 78, 45))
        self.setGraphicsEffect(shadow)
        esc = QShortcut(QKeySequence("Escape"), self)
        esc.activated.connect(self.cancel_requested.emit)
        enter = QShortcut(QKeySequence("Return"), self)
        enter.activated.connect(self._apply)

    def _build(self, object_name: str, current_height: float, max_out: float, max_in: float) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 13)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(9)
        badge = QLabel()
        badge.setFixedSize(theme.px(28), theme.px(28))
        badge.setPixmap(icons.make_icon("pull", theme.ACCENT_STRONG, 18).pixmap(18, 18))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("推拉")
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

        info = QHBoxLayout()
        current = QLabel(f"当前高度  {current_height:.1f} mm")
        current.setStyleSheet(f"color: {theme.TEXT_SOFT}; background: transparent; font-size: {theme.fs(9.5)}; font-weight: 600;")
        info.addWidget(current)
        info.addStretch(1)
        layout.addLayout(info)

        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel("顶面移动")
        label.setFixedWidth(theme.px(72))
        label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        row.addWidget(label)
        self.distance = QDoubleSpinBox()
        self.distance.setRange(-max_in, max_out)
        self.distance.setDecimals(1)
        self.distance.setValue(min(5.0, max_out))
        self.distance.setSuffix(" mm")
        self.distance.setFixedHeight(theme.px(29))
        self.distance.setStyleSheet(
            f"QDoubleSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 4px; padding: 2px 7px; font-size: {theme.fs(10)}; }}"
            f"QDoubleSpinBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
        )
        row.addWidget(self.distance, 1)
        layout.addLayout(row)

        note = QLabel("正数向外，负数向内 · 作用于顶面；竖直摆放的实体")
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.8)};")
        layout.addWidget(note)
        layout.addStretch(1)

        footer = QHBoxLayout()
        footer.setSpacing(7)
        footer.addStretch(1)
        cancel = TextButton("取消", kind="soft", font_size=10, height=28)
        cancel.setFixedWidth(theme.px(64))
        cancel.clicked.connect(self.cancel_requested)
        footer.addWidget(cancel)
        apply_btn = QPushButton("推拉")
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
        self.distance.interpretText()
        self.apply_requested.emit(float(self.distance.value()))

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 6, 6)
