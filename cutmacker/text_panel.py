"""Floating Text command panel."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PyQt6.QtWidgets import (
    QDoubleSpinBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .widgets import IconButton, TextButton


class TextPanel(QFrame):
    apply_requested = pyqtSignal(dict)
    cancel_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(theme.px(382), theme.px(250))
        self._build()
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(48, 32, 78, 45))
        self.setGraphicsEffect(shadow)
        esc = QShortcut(QKeySequence("Escape"), self)
        esc.activated.connect(self.cancel_requested.emit)
        enter = QShortcut(QKeySequence("Return"), self)
        enter.activated.connect(self._apply)

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 13)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(9)
        badge = QLabel()
        badge.setFixedSize(theme.px(28), theme.px(28))
        badge.setPixmap(icons.make_icon("text", theme.ACCENT_STRONG, 18).pixmap(18, 18))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("文字")
        title.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(13)}; font-weight: 600;")
        sub = QLabel("字体轮廓 · 平放底面 · 向上拉伸")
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

        text_label = QLabel("文字内容")
        text_label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)}; font-weight: 600;")
        layout.addWidget(text_label)
        self.text_edit = QLineEdit("CUT-MACKER")
        self.text_edit.setPlaceholderText("输入文字")
        self.text_edit.setMaxLength(24)
        self.text_edit.setFixedHeight(theme.px(31))
        self.text_edit.setStyleSheet(
            f"QLineEdit {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 4px; "
            f"padding: 3px 8px; font-size: {theme.fs(11)}; color: {theme.TEXT}; }}"
            f"QLineEdit:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
        )
        layout.addWidget(self.text_edit)

        row = QHBoxLayout()
        row.setSpacing(8)
        height_label = QLabel("字高")
        height_label.setFixedWidth(theme.px(48))
        height_label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        row.addWidget(height_label)
        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(2.0, 300.0)
        self.height_spin.setDecimals(1)
        self.height_spin.setValue(20.0)
        self.height_spin.setSuffix(" mm")
        self.height_spin.setFixedHeight(theme.px(28))
        self.height_spin.setStyleSheet(self._spin_qss())
        row.addWidget(self.height_spin, 1)
        thickness_label = QLabel("厚度")
        thickness_label.setFixedWidth(theme.px(38))
        thickness_label.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9.5)};")
        row.addWidget(thickness_label)
        self.thickness_spin = QDoubleSpinBox()
        self.thickness_spin.setRange(0.5, 100.0)
        self.thickness_spin.setDecimals(1)
        self.thickness_spin.setValue(5.0)
        self.thickness_spin.setSuffix(" mm")
        self.thickness_spin.setFixedHeight(theme.px(28))
        self.thickness_spin.setStyleSheet(self._spin_qss())
        row.addWidget(self.thickness_spin, 1)
        layout.addLayout(row)

        note = QLabel("使用界面字体轮廓；复杂字形或过长文字可能需要几秒。")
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
        apply_btn = QPushButton("创建文字")
        apply_btn.setFixedSize(theme.px(88), theme.px(28))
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

    def _spin_qss(self) -> str:
        return (
            f"QDoubleSpinBox {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 4px; padding: 2px 6px; font-size: {theme.fs(10)}; }}"
            f"QDoubleSpinBox:focus {{ background: white; border-color: {theme.ACCENT_LINE}; }}"
        )

    def _apply(self) -> None:
        self.height_spin.interpretText()
        self.thickness_spin.interpretText()
        self.apply_requested.emit(
            {
                "text": self.text_edit.text(),
                "height": float(self.height_spin.value()),
                "thickness": float(self.thickness_spin.value()),
            }
        )

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 6, 6)
