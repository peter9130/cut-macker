"""MCP control panel — how to connect an AI agent to this copy of the app."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .mcp_config import claude_line, client_config_json, server_command, tool_count, tool_names

DOCS_URL = "https://github.com/peter9130/cut-macker/blob/master/MCP.md"

_MONO = (
    f"QPlainTextEdit {{ background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; border-radius: 8px; "
    f"padding: 6px 8px; font-family: 'SF Mono', Menlo, Consolas, monospace; font-size: {theme.fs(9)}; "
    f"color: {theme.TEXT_SOFT}; }}"
)


class McpPanel(QDialog):
    """Small modal card with the exact commands an MCP client needs."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedSize(theme.px(576), theme.px(672))
        self._build()
        self._center()

    # -- layout --------------------------------------------------------
    def _center(self) -> None:
        if self.parentWidget():
            geo = self.parentWidget().geometry()
            self.move(geo.center() - self.rect().center())

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(9)

        top = QHBoxLayout()
        top.setSpacing(10)
        badge = QLabel()
        badge.setFixedSize(theme.px(38), theme.px(38))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setPixmap(icons.make_icon("sparkle", theme.ACCENT_STRONG, 22).pixmap(22, 22))
        top.addWidget(badge)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        title = QLabel("MCP 控制面板")
        title.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(15)}; font-weight: 700;")
        sub = QLabel("让 Claude Code / Codex / Cursor 直接驱动建模内核")
        sub.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9)};")
        titles.addWidget(title)
        titles.addWidget(sub)
        top.addLayout(titles, 1)

        close = QPushButton("关闭")
        close.setFixedSize(theme.px(56), theme.px(26))
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {theme.MUTED}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 6px; font-size: {theme.fs(9.5)}; }}"
            f"QPushButton:hover {{ background: {theme.SURFACE_2}; color: {theme.TEXT}; }}"
        )
        close.clicked.connect(self.accept)
        top.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)

        layout.addWidget(self._rule())

        names = tool_names()
        status = QLabel(f"● MCP 服务器就绪 · stdio JSON-RPC · {len(names)} 个工具")
        status.setStyleSheet(
            f"color: {theme.MINT}; background: {theme.SURFACE_2}; border-radius: 8px; "
            f"padding: 6px 10px; font-size: {theme.fs(9.5)}; font-weight: 600;"
        )
        layout.addWidget(status)

        layout.addWidget(self._section("启动命令", "在终端里直接跑，用于验证服务器是否正常："))
        layout.addWidget(self._block(server_command(), height=72))

        layout.addWidget(self._section("Claude Code", "一行接入："))
        layout.addWidget(self._block(claude_line(), height=86))

        layout.addWidget(self._section("其他客户端（JSON 配置）", "Codex / Cursor 等把这段贴进 MCP 配置："))
        layout.addWidget(self._block(client_config_json(), height=150))

        tools = QLabel("工具：" + " · ".join(names))
        tools.setWordWrap(True)
        tools.setStyleSheet(f"color: {theme.FAINT}; background: transparent; font-size: {theme.fs(8.6)};")
        layout.addWidget(tools)

        note = QLabel(
            "AI 客户端会自己拉起一个独立的建模进程，它不和当前窗口共享模型；"
            "想接着改窗口里的零件，先用「保存」写出 .cutm，再在对话里让代理打开它。"
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(9)};")
        layout.addWidget(note)

        layout.addStretch(1)
        footer = QHBoxLayout()
        footer.addStretch(1)
        docs = QPushButton("打开文档")
        docs.setFixedSize(theme.px(84), theme.px(28))
        docs.setCursor(Qt.CursorShape.PointingHandCursor)
        docs.setStyleSheet(
            f"QPushButton {{ background: {theme.SURFACE_2}; color: {theme.TEXT}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 6px; font-size: {theme.fs(10)}; }}"
            f"QPushButton:hover {{ background: {theme.SURFACE_3}; }}"
        )
        docs.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(DOCS_URL)))
        footer.addWidget(docs)

        done = QPushButton("完成")
        done.setFixedSize(theme.px(70), theme.px(28))
        done.setCursor(Qt.CursorShape.PointingHandCursor)
        done.setStyleSheet(
            f"QPushButton {{ background: {theme.ACCENT_STRONG}; color: white; border: none; border-radius: 6px; "
            f"font-size: {theme.fs(10.5)}; font-weight: 500; }}"
            f"QPushButton:hover {{ background: {theme.ACCENT_DARK}; }}"
        )
        done.clicked.connect(self.accept)
        footer.addWidget(done)
        layout.addLayout(footer)

    def _rule(self) -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.BORDER};")
        return line

    def _section(self, title: str, hint: str) -> QWidget:
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 2, 0, 0)
        column.setSpacing(2)
        label = QLabel(title)
        label.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(10)}; font-weight: 600;")
        caption = QLabel(hint)
        caption.setStyleSheet(f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(8.8)};")
        column.addWidget(label)
        column.addWidget(caption)
        return box

    def _block(self, text: str, height: int) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        view = QPlainTextEdit(text)
        view.setReadOnly(True)
        view.setFixedHeight(theme.px(height))
        view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        view.setStyleSheet(_MONO)
        row.addWidget(view, 1)

        copy = QPushButton("复制")
        copy.setFixedSize(theme.px(52), theme.px(26))
        copy.setCursor(Qt.CursorShape.PointingHandCursor)
        copy.setStyleSheet(
            f"QPushButton {{ background: {theme.SURFACE_2}; color: {theme.TEXT}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 6px; font-size: {theme.fs(9.5)}; }}"
            f"QPushButton:hover {{ background: {theme.SURFACE_3}; }}"
        )

        def do_copy() -> None:
            QApplication.clipboard().setText(text)
            copy.setText("已复制")
            copy.setEnabled(False)

        copy.clicked.connect(do_copy)
        row.addWidget(copy, 0, Qt.AlignmentFlag.AlignTop)
        return holder

    # -- painting ------------------------------------------------------
    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER_STRONG), 1))
        p.setBrush(QColor(255, 255, 255, 252))
        p.drawRoundedRect(rect, 12, 12)


def tool_summary() -> str:
    """Text used by the menu item and tests."""
    return f"{tool_count()} 个工具"
