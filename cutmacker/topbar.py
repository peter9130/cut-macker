"""Title bar and the 123D-inspired application toolbar."""

from __future__ import annotations

import sys

from PyQt6.QtCore import QPoint, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QMenu, QWidget

from . import icons, theme

MOD = "⌘" if sys.platform == "darwin" else "Ctrl"
SHIFT = "⇧" if sys.platform == "darwin" else "Shift"
from .widgets import AccountButton, BrandButton, IconButton, Separator, TextButton


class TitleBar(QWidget):
    """Compact native-looking title strip with rounded window corners."""

    minimize_requested = pyqtSignal()
    maximize_requested = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(theme.px(34))
        self._radius = 12
        self._manual_drag = False
        self._drag_offset = QPoint(0, 0)
        self._title = "未命名"
        self._build()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 3, 7, 2)
        layout.setSpacing(7)

        mark = QLabel()
        mark.setPixmap(icons.make_icon("cube", theme.ACCENT_STRONG, 14).pixmap(14, 14))
        mark.setFixedSize(14, 14)
        mark.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(mark)

        self.title_label = QLabel("未命名 · CUT-MACKER")
        self.title_label.setStyleSheet(
            f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(11.5)};"
        )
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_label)
        layout.addStretch(1)

        self.min_btn = IconButton("minimize", size=theme.px(27), icon_size=theme.px(12), kind="window", tooltip="最小化")
        self.max_btn = IconButton("maximize", size=theme.px(27), icon_size=theme.px(11), kind="window", tooltip="最大化")
        self.close_btn = IconButton("close", size=theme.px(27), icon_size=theme.px(12), kind="close", tooltip="关闭")
        self.min_btn.clicked.connect(self.minimize_requested)
        self.max_btn.clicked.connect(self.maximize_requested)
        self.close_btn.clicked.connect(self.close_requested)
        for btn in (self.min_btn, self.max_btn, self.close_btn):
            layout.addWidget(btn)

    def set_title(self, project_name: str, dirty: bool = False) -> None:
        name = project_name.strip() or "未命名"
        self._title = name
        suffix = " · CUT-MACKER"
        fm = QFontMetricsF(theme.font(11.5))
        available = max(80, self.width() - 180)
        text = fm.elidedText(name, Qt.TextElideMode.ElideRight, available) + suffix
        self.title_label.setText(text)
        self.setToolTip(f"{name} · CUT-MACKER" + ("（未保存）" if dirty else ""))

    def set_maximized(self, maximized: bool) -> None:
        self.max_btn.set_icon_name("restore" if maximized else "maximize")
        self.max_btn.setToolTip("还原" if maximized else "最大化")

    def set_corner_radius(self, radius: int) -> None:
        self._radius = max(0, int(radius))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = self._radius
        w, h = self.width(), self.height()
        path = QPainterPath()
        if r > 0:
            path.moveTo(r, 0)
            path.lineTo(w - r, 0)
            path.quadTo(w, 0, w, r)
            path.lineTo(w, h)
            path.lineTo(0, h)
            path.lineTo(0, r)
            path.quadTo(0, 0, r, 0)
            path.closeSubpath()
        else:
            path.addRect(0, 0, w, h)
        p.fillPath(path, QColor("#F7F4FA"))
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawLine(0, h - 1, w, h - 1)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._manual_drag = True
            self._drag_offset = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._manual_drag and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._manual_drag = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximize_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class TopBar(QWidget):
    undo_requested = pyqtSignal()
    maximize_requested = pyqtSignal()
    redo_requested = pyqtSignal()
    brand_menu_requested = pyqtSignal()
    primitive_requested = pyqtSignal(str)
    sketch_requested = pyqtSignal()
    tool_requested = pyqtSignal(str)
    action_requested = pyqtSignal(str)
    boolean_requested = pyqtSignal(str)
    save_requested = pyqtSignal()
    help_requested = pyqtSignal()
    account_menu_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(theme.px(58))
        self.setObjectName("TopBar")
        self._manual_drag = False
        self._drag_offset = QPoint(0, 0)
        self._build()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 12, 0)
        layout.setSpacing(1)

        self.brand = BrandButton()
        self.brand.clicked.connect(self.brand_menu_requested)
        layout.addWidget(self.brand)
        layout.addSpacing(5)

        self.undo_btn = self._toolbar_button("undo", f"撤销  {MOD}Z", size=32)
        self.redo_btn = self._toolbar_button("redo", f"重做  {SHIFT}{MOD}Z", size=32)
        self.undo_btn.clicked.connect(self.undo_requested)
        self.redo_btn.clicked.connect(self.redo_requested)
        self.undo_btn.setEnabled(False)
        self.redo_btn.setEnabled(False)
        layout.addWidget(self.undo_btn)
        layout.addWidget(self.redo_btn)
        layout.addWidget(self._separator())

        self.select_btn = self._toolbar_button("select", "选择  (V)", checkable=True)
        self.select_btn.setChecked(True)
        layout.addWidget(self.select_btn)
        layout.addWidget(self._separator())

        self._group_buttons: list = []
        for kind, label in [
            ("box", "添加长方体"),
            ("cylinder", "添加圆柱"),
            ("sphere", "添加球体"),
        ]:
            btn = self._toolbar_button(kind, label)
            btn.clicked.connect(lambda _checked=False, k=kind: self.primitive_requested.emit(k))
            layout.addWidget(btn)
            self._group_buttons.append(btn)

        layout.addWidget(self._separator())
        self.sketch_btn = self._toolbar_button("sketch", "草图  (K)")
        self.sketch_btn.clicked.connect(self.sketch_requested)
        layout.addWidget(self.sketch_btn)

        layout.addWidget(self._separator())
        for icon, label, action in [
            ("pull", "拉伸草图：选择保留草图后向上拉伸", "sketch_extrude"),
            ("fillet", "圆角：将实体锐边倒圆", "fillet"),
            ("chamfer", "倒角：将锐边切成平直斜面", "chamfer"),
            ("shell", "抽壳", "shell"),
            ("split", "分割：用坐标平面切分实体", "split"),
            ("hole", "打孔：在选中实体上钻孔，可沉头/螺纹", "hole"),
            ("sweep", "扫掠：把选中的草图沿路径扫成实体", "sweep"),
        ]:
            btn = self._toolbar_button(icon, label)
            btn.clicked.connect(lambda _checked=False, a=action: self.action_requested.emit(a))
            layout.addWidget(btn)
            if action == "sketch_extrude":
                self.pull_btn = btn

        layout.addWidget(self._separator())
        self._tools: dict[str, IconButton] = {}
        for icon, tool, label in [
            ("move", "move", "移动  (M)"),
            ("rotate", "rotate", "旋转  (R)"),
            ("scale", "scale", "缩放  (S)"),
        ]:
            btn = self._toolbar_button(icon, label, checkable=True)
            btn.clicked.connect(lambda _checked=False, t=tool: self.tool_requested.emit(t))
            layout.addWidget(btn)
            self._tools[tool] = btn
        self._tool_group = QButtonGroup(self)
        self._tool_group.setExclusive(True)
        self._tool_group.addButton(self.select_btn)
        for btn in self._tools.values():
            self._tool_group.addButton(btn)

        self.select_btn.clicked.connect(lambda _checked=False: self.tool_requested.emit("select"))

        layout.addWidget(self._separator())
        self.duplicate_btn = self._toolbar_button("copy", f"复制  ({MOD}D)")
        self.duplicate_btn.clicked.connect(lambda: self.action_requested.emit("duplicate"))
        layout.addWidget(self.duplicate_btn)
        self.combine_btn = self._toolbar_button("combine", "布尔：合并 / 相减 / 相交")
        self._boolean_menu = QMenu(self)
        for label, operation in [
            ("合并（并集）", "union"),
            ("相减（第一个减第二个）", "subtract"),
            ("相交", "intersect"),
        ]:
            act = self._boolean_menu.addAction(label)
            act.triggered.connect(lambda _checked=False, op=operation: self.boolean_requested.emit(op))
        self.combine_btn.clicked.connect(
            lambda: self._boolean_menu.exec(
                self.combine_btn.mapToGlobal(QPoint(self.combine_btn.width() // 2, self.combine_btn.height()))
            )
        )
        layout.addWidget(self.combine_btn)

        layout.addWidget(self._separator())
        for icon, label, action in [
            ("text", "文字", "text"),
            ("measure", "测量", "measure"),
            ("material", "材质", "material"),
        ]:
            btn = self._toolbar_button(icon, label)
            btn.clicked.connect(lambda _checked=False, a=action: self.action_requested.emit(a))
            layout.addWidget(btn)

        layout.addStretch(1)

        self.saved_btn = TextButton("已保存", icon_name="check", kind="saved", font_size=10.2, height=28)
        self.saved_btn.setFixedWidth(theme.px(74))
        self.saved_btn.setToolTip("项目已保存到本地")
        self.saved_btn.clicked.connect(self.save_requested)
        layout.addWidget(self.saved_btn)
        layout.addSpacing(6)

        self.help_btn = IconButton("help", size=30, icon_size=17, kind="circle", tooltip="帮助与快捷键")
        self.help_btn.clicked.connect(self.help_requested)
        layout.addWidget(self.help_btn)

        self.account = AccountButton("本地用户")
        self.account.clicked.connect(self.account_menu_requested)
        layout.addWidget(self.account)

    def _toolbar_button(self, icon: str, tooltip: str, *, checkable: bool = False, size: int = 33) -> IconButton:
        return IconButton(icon, size=size, icon_size=18, tooltip=tooltip, checkable=checkable)

    def _separator(self) -> Separator:
        sep = Separator()
        sep.setFixedHeight(22)
        sep.setStyleSheet(f"background: {theme.BORDER};")
        return sep

    # ------------------------------------------------------------------
    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#FBF9FD"))
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)

    # ------------------------------------------------------------------
    def set_undo_redo(self, can_undo: bool, can_redo: bool) -> None:
        self.undo_btn.setEnabled(can_undo)
        self.redo_btn.setEnabled(can_redo)

    def set_saved(self, saved: bool) -> None:
        self.saved_btn.setText("已保存" if saved else "未保存")
        self.saved_btn.setToolTip("项目已保存到本地" if saved else "有未保存的修改，点击保存")
        self.saved_btn.set_icon_name("check" if saved else "save")
        self.saved_btn.setFixedWidth(theme.px(74 if saved else 82))
        self.saved_btn.update()

    def set_active_tool(self, tool: str) -> None:
        self.select_btn.setChecked(tool == "select")
        for name, btn in self._tools.items():
            btn.setChecked(name == tool)
        if tool not in ("select", "move", "rotate", "scale"):
            self.select_btn.setChecked(True)

    # ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._manual_drag = True
            self._drag_offset = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._manual_drag and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._manual_drag = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximize_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)
