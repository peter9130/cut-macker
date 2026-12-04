"""Main application window and project orchestration."""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QIcon,
    QKeySequence,
    QDesktopServices,
    QPainter,
    QPen,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .appicon import app_icon
from .geometry import History, Scene, build_sample_scene, export_stl
from .mcp_panel import McpPanel
from .sidebar import SidePanel
from .topbar import TitleBar, TopBar
from .updater import HOME_URL, UpdateInfo, UpdateManager, install_update
from .viewport import Viewport
from .widgets import InvisibleSizeGrip, TextButton, Toast, WindowBorder

IS_MAC = sys.platform == "darwin"
MOD = "⌘" if IS_MAC else "Ctrl"
SHIFT = "⇧" if IS_MAC else "Shift"
OPT = "⌥" if IS_MAC else "Alt"


def _app_icon() -> QIcon:
    """Window / taskbar icon, drawn from the shared vector icon module."""
    return app_icon()


class InfoDialog(QDialog):
    """Frameless, softly rounded about / shortcuts dialog."""

    def __init__(self, parent: QWidget, mode: str = "shortcuts") -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.mode = mode
        self._drag = None
        self.setFixedSize(theme.px(452), theme.px(710 if mode == "shortcuts" else 700))
        self._build()
        self._center()

    def _center(self) -> None:
        if self.parentWidget():
            geo = self.parentWidget().geometry()
            self.move(geo.center() - self.rect().center())

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 22)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        mark = QLabel()
        mark.setPixmap(_app_icon().pixmap(44, 44))
        top.addWidget(mark)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("CUT-MACKER")
        title.setMinimumHeight(22)
        title.setStyleSheet(
            f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(17)}; font-weight: 800; letter-spacing: 1.2px;"
        )
        sub = QLabel("三维设计  ·  v0.16.2 预览版")
        sub.setStyleSheet(
            f"color: {theme.MUTED}; background: transparent; font-size: {theme.fs(8)}; font-weight: 700; letter-spacing: 1.2px;"
        )
        title_box.addWidget(title)
        title_box.addWidget(sub)
        top.addLayout(title_box, 1)
        close = icons.make_icon("close", theme.MUTED, 14)
        from .widgets import IconButton

        close_btn = IconButton("close", size=28, icon_size=14, kind="ghost", tooltip="关闭")
        close_btn.clicked.connect(self.reject)
        top.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)

        layout.addWidget(self._rule())

        if self.mode == "about":
            body = QLabel(
                "一个跨平台的三维建模工作台，界面沿用 123D Design 的操作分区，并改为淡紫色主题。\n\n"
                "从图元或 2D 草图开始搭建模型，使用移动、旋转、缩放和圆角调整形体，最后导出 STL 用于打印。"
                "渲染和界面均由 PyQt6 绘制，不依赖 OpenGL，因此 macOS、Windows 和 Linux 上表现一致。\n\n"
                "v0.15 已补齐草图、拉伸、旋转成型、放样、图案阵列、对齐、布尔运算、抽壳、倒角、三维文字、推拉、分割和按屏幕分辨率自动缩放字体；草图会保留在画布并可显示/清除；新增自动检查、确认后下载校验并安装更新。"
            )
            body.setWordWrap(True)
            body.setStyleSheet(f"color: {theme.TEXT_SOFT}; font-size: {theme.fs(11)}; line-height: 1.55;")
            layout.addWidget(body)

            feature_title = QLabel("当前版本")
            feature_title.setStyleSheet(f"color: {theme.MUTED}; font-size: {theme.fs(8)}; font-weight: 700; letter-spacing: 1.2px;")
            layout.addWidget(feature_title)
            for label in [
                "六种基础图元：长方体、圆柱、球体、圆锥、圆环、棱锥",
                "2D 草图：矩形、圆形、折线、正六边形",
                "闭合草图一键拉伸成实体，可一次拉伸多个轮廓",
                "移动、旋转、缩放、圆角与数值变换",
                "分辨率自适应界面缩放与中文字体",
                "图案：矩形阵列、圆周阵列、镜像副本",
                "对齐：X / Y / Z 三轴九种边界对齐",
                "布尔运算：合并、相减、相交（两实体）",
                "抽壳：长方体 / 圆柱，移除顶面向内抽壳",
                "倒角：长方体全部锐边的平直倒角",
                "三维文字：字体轮廓、挖孔、向上拉伸",
                "推拉：长方体/圆柱/圆锥/圆台/拉伸实体的顶面",
                "分割：用 X/Y/Z 坐标平面切成两个实体",
                "旋转成型：闭合草图绕 X / Z 轴 360°",
                "放样：最后两个闭合轮廓生成上下放样实体",
                "保留草图可选中、移动、旋转、缩放和再次拉伸",
                "XYZ 轴向移动/缩放手柄",
                "草图选中后可直接拖向上轴拉伸",
                "自动检查更新，确认后下载校验并安装",
                "撤销 / 重做、复制、材质与 STL 导出",
            ]:
                row = QHBoxLayout()
                row.setSpacing(8)
                dot = QLabel()
                dot.setPixmap(icons.make_icon("check", theme.ACCENT, 13).pixmap(13, 13))
                row.addWidget(dot)
                text = QLabel(label)
                text.setStyleSheet(f"color: {theme.TEXT_SOFT}; font-size: {theme.fs(10.2)};")
                row.addWidget(text, 1)
                layout.addLayout(row)

            layout.addStretch(1)
            footer = QLabel(f"Python 3  ·  PyQt6  ·  界面缩放 {int(theme.ui_scale() * 100)}%")
            footer.setStyleSheet(f"color: {theme.FAINT}; font-size: {theme.fs(8.8)};")
            layout.addWidget(footer)
        else:
            intro = QLabel("常用的视图操作与快捷键。")
            intro.setStyleSheet(f"color: {theme.TEXT_SOFT}; font-size: {theme.fs(11)};")
            layout.addWidget(intro)

            groups = [
                ("视图", [
                    ("环绕", "右键拖动"),
                    ("平移", "中键拖动"),
                    ("缩放", "滚轮"),
                    ("适配全部", "F"),
                ]),
                ("工具", [
                    ("选择", "V"),
                    ("移动", "M"),
                    ("旋转", "R"),
                    ("缩放", "S"),
                ]),
                ("项目", [
                    ("撤销", f"{MOD}Z"),
                    ("复制", f"{MOD}D"),
                    ("删除", "⌫"),
                    ("保存", f"{MOD}S"),
                ]),
            ]
            for group, rows in groups:
                label = QLabel(group)
                label.setStyleSheet(f"color: {theme.MUTED}; font-size: {theme.fs(8)}; font-weight: 700; letter-spacing: 1.2px;")
                layout.addWidget(label)
                for name, keys in rows:
                    row = QHBoxLayout()
                    row.setContentsMargins(2, 0, 2, 0)
                    left = QLabel(name)
                    left.setMinimumHeight(20)
                    left.setStyleSheet(f"color: {theme.TEXT_SOFT}; background: transparent; font-size: {theme.fs(10.3)};")
                    row.addWidget(left)
                    row.addStretch(1)
                    key = QLabel(keys)
                    key.setMinimumHeight(20)
                    key.setStyleSheet(
                        f"color: {theme.TEXT_SOFT}; background: {theme.SURFACE_2}; border: 1px solid {theme.BORDER}; "
                        f"border-radius: 6px; padding: 1px 8px; font-size: {theme.fs(9)}; font-weight: 600;"
                    )
                    row.addWidget(key)
                    layout.addLayout(row)
            layout.addStretch(1)

        layout.addWidget(self._rule())
        bottom = QHBoxLayout()
        note = QLabel("提示：双击对象可聚焦显示。")
        note.setStyleSheet(f"color: {theme.FAINT}; font-size: {theme.fs(8.8)};")
        bottom.addWidget(note)
        bottom.addStretch(1)
        done = TextButton("关闭", kind="soft", font_size=10.2, height=30)
        done.setFixedWidth(76)
        done.clicked.connect(self.accept)
        bottom.addWidget(done)
        layout.addLayout(bottom)

    def _rule(self) -> QWidget:
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.BORDER};")
        return line

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor(theme.SURFACE))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 18, 18)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag = None
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, initial_scene: Scene | None = None, initial_path: str | None = None) -> None:
        super().__init__()
        self._initial_fit_done = False
        self._sidebar_visible = True
        self.path: str | None = initial_path
        self.scene = initial_scene or build_sample_scene()
        self.history = History(self.scene)
        self._history_edit_open = False
        self.setWindowTitle("Cut-Macker 三维设计")
        self.setWindowIcon(_app_icon())
        self._set_initial_size()
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowSystemMenuHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        self._build()
        self._wire()
        self._install_shortcuts()
        self._refresh_all()
        if self.path:
            self.scene.name = Path(self.path).stem
            self.scene.dirty = False
        self.topbar.set_saved(not self.scene.dirty)
        self._update_window_title()
        self._apply_window_shape()
        self._init_updater()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _set_initial_size(self) -> None:
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            max_w = max(1100, avail.width() - 40)
            max_h = max(700, avail.height() - 40)
            min_w = min(theme.px(1262), max_w)
            min_h = min(theme.px(720), max_h)
            self.setMinimumSize(min_w, min_h)
            width = min(theme.px(1560), max_w)
            height = min(theme.px(952), max_h)
        else:
            width, height = 1500, 920
        self.resize(width, height)
        if screen:
            avail = screen.availableGeometry()
            self.move(avail.center().x() - self.width() // 2, avail.center().y() - self.height() // 2)

    def _build(self) -> None:
        central = QWidget()
        central.setObjectName("CutMackerRoot")
        central.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        central.setAutoFillBackground(False)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)
        self._central = central

        self.titlebar = TitleBar()
        layout.addWidget(self.titlebar)

        self.topbar = TopBar()
        layout.addWidget(self.topbar)

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        self.viewport = Viewport(self.scene, self.history)
        self.sidebar = SidePanel(self.scene)
        body_layout.addWidget(self.viewport, 1)
        body_layout.addWidget(self.sidebar)
        layout.addWidget(body, 1)

        self.border = WindowBorder(central)
        self.border.raise_()
        self.grip = InvisibleSizeGrip(central)
        self.grip.raise_()
        self.toast = Toast(self)

    def _wire(self) -> None:
        self.topbar.undo_requested.connect(self.undo)
        self.topbar.redo_requested.connect(self.redo)
        self.topbar.brand_menu_requested.connect(self.show_project_menu)
        self.topbar.primitive_requested.connect(self.viewport.add_primitive)
        self.topbar.sketch_requested.connect(self.viewport.enter_sketch_mode)
        self.topbar.tool_requested.connect(self.viewport.set_transform_tool)
        self.topbar.action_requested.connect(self._handle_top_action)
        self.topbar.boolean_requested.connect(self.viewport.boolean_selected)
        self.topbar.save_requested.connect(self.save_project)
        self.topbar.help_requested.connect(self.show_shortcuts)
        self.topbar.account_menu_requested.connect(self.show_account_menu)
        self.topbar.maximize_requested.connect(self.toggle_maximize)

        self.titlebar.minimize_requested.connect(self.showMinimized)
        self.titlebar.maximize_requested.connect(self.toggle_maximize)
        self.titlebar.close_requested.connect(self.close)

        self.viewport.selection_changed.connect(self._on_selection_changed)
        self.viewport.object_changed.connect(self._on_object_changed)
        self.viewport.structure_changed.connect(self._on_structure_changed)
        self.viewport.tool_changed.connect(self._on_tool_changed)
        self.viewport.material_panel_requested.connect(self.sidebar.show_materials)
        self.viewport.export_requested.connect(self.export_stl_file)
        self.viewport.toast_requested.connect(self.toast.show_message)
        self.viewport.units_changed.connect(self.sidebar.set_units)
        self.viewport.sketch_mode_changed.connect(self.sidebar.set_sketch_mode)

        self.sidebar.object_selected.connect(self._on_sidebar_select)
        self.sidebar.visibility_toggled.connect(self._on_sidebar_visibility)
        self.sidebar.primitive_requested.connect(self.viewport.add_primitive)
        self.sidebar.material_requested.connect(self.viewport.apply_material)
        self.sidebar.transform_edit_started.connect(self._sidebar_edit_started)
        self.sidebar.transform_edited.connect(self._sidebar_edited)
        self.sidebar.transform_edit_finished.connect(self._sidebar_edit_finished)
        self.sidebar.frame_requested.connect(self._on_sidebar_frame)
        self.sidebar.hide_requested.connect(self.toggle_sidebar)

    def _install_shortcuts(self) -> None:
        def shortcut(key, callback, parent=None):
            sc = QShortcut(QKeySequence(key), parent or self)
            sc.activated.connect(callback)
            return sc

        shortcut(QKeySequence.StandardKey.New, self.new_project)
        shortcut(QKeySequence.StandardKey.Open, self.open_project)
        shortcut(QKeySequence.StandardKey.Save, self.save_project)
        save_as = f"{'Meta' if IS_MAC else 'Ctrl'}+Shift+S"
        shortcut(save_as, self.save_project_as)
        shortcut(QKeySequence.StandardKey.Undo, self.undo)
        shortcut(QKeySequence.StandardKey.Redo, self.redo)
        toggle_side = "Meta+\\" if IS_MAC else f"{MOD}+\\"
        shortcut(toggle_side, self.toggle_sidebar)

        # Tool shortcuts are scoped to the viewport so they never interfere
        # with typing in the inspector fields.
        scoped = [
            ("K", self.viewport.enter_sketch_mode),
            ("V", lambda: self.viewport.set_transform_tool("select")),
            ("M", lambda: self.viewport.set_transform_tool("move")),
            ("R", lambda: self.viewport.set_transform_tool("rotate")),
            ("S", lambda: self.viewport.set_transform_tool("scale")),
            ("F", self.viewport.fit_view),
            ("G", self.viewport.toggle_grid),
            ("Shift+G", self.viewport.toggle_shadows),
            (f"{'Meta' if IS_MAC else 'Ctrl'}+D", self.viewport.duplicate_selected),
        ]
        for key, cb in scoped:
            sc = QShortcut(QKeySequence(key), self.viewport)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(cb)

    # ------------------------------------------------------------------
    # Menus
    # ------------------------------------------------------------------
    def _menu(self) -> QMenu:
        menu = QMenu(self)
        return menu

    def _action(self, menu: QMenu, title: str, icon: str, callback, shortcut: str | None = None):
        action = menu.addAction(icons.make_icon(icon, theme.TEXT_SOFT, 15), title)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(callback)
        return action

    def show_project_menu(self) -> None:
        menu = self._menu()
        self._action(menu, "新建项目", "plus", self.new_project, f"{MOD}+N")
        self._action(menu, "打开项目…", "folder", self.open_project, f"{MOD}+O")
        self._action(menu, "保存", "save", self.save_project, f"{MOD}+S")
        self._action(menu, "另存为…", "save", self.save_project_as)
        self._action(menu, "导出 STL…", "export", self.export_stl_file)
        menu.addSeparator()
        self._action(menu, "加载示例场景", "sparkle", self.load_sample)
        self._action(menu, "新建空白画布", "cube", self.new_project)
        self._action(menu, "新建草图", "sketch", self.viewport.enter_sketch_mode, "K")
        self._action(menu, "推拉实体顶面", "pull", self.viewport.open_pull_panel)
        sketches_action = menu.addAction(
            icons.make_icon("eye" if self.viewport.has_visible_sketches() else "eye_off", theme.TEXT_SOFT, 15),
            "显示草图",
        )
        sketches_action.setCheckable(True)
        sketches_action.setChecked(self.viewport.has_visible_sketches())
        sketches_action.triggered.connect(self.viewport.set_sketches_visible)
        clear_action = menu.addAction(icons.make_icon("trash", theme.TEXT_SOFT, 15), "清除全部草图")
        clear_action.setEnabled(bool(self.scene.sketches))
        clear_action.triggered.connect(self.viewport.clear_sketches)
        menu.addSeparator()
        self._action(menu, "MCP 控制面板…", "sparkle", self.show_mcp_panel)
        self._action(menu, "检查更新…", "cloud", self.check_updates_manual)
        self._action(menu, "键盘快捷键", "help", self.show_shortcuts)
        self._action(menu, "关于 Cut-Macker", "material", self.show_about)
        menu.addSeparator()
        self._action(menu, "退出", "close", self.close)
        menu.exec(self.topbar.brand.mapToGlobal(QPoint(10, self.topbar.brand.height() - 8)))

    def show_account_menu(self) -> None:
        menu = self._menu()
        self._action(menu, "关于 Cut-Macker", "sparkle", self.show_about)
        self._action(menu, "键盘快捷键", "help", self.show_shortcuts)
        self._action(menu, "材质库", "material", self.sidebar.show_materials)
        menu.addSeparator()
        self._action(menu, "显示/隐藏设计面板", "layers", self.toggle_sidebar, f"{MOD}+\\")
        menu.addSeparator()
        self._action(menu, "退出", "close", self.close)
        menu.exec(self.topbar.account.mapToGlobal(QPoint(0, self.topbar.account.height() + 5)))

    def show_about(self) -> None:
        InfoDialog(self, "about").exec()

    def show_shortcuts(self) -> None:
        InfoDialog(self, "shortcuts").exec()

    # ------------------------------------------------------------------
    # Notification / state
    # ------------------------------------------------------------------
    def _update_window_title(self) -> None:
        self.setWindowTitle(f"{self.scene.name} · Cut-Macker 三维设计")
        if hasattr(self, "titlebar"):
            self.titlebar.set_title(self.scene.name, self.scene.dirty)

    def _sync_chrome(self) -> None:
        self.topbar.set_undo_redo(self.history.can_undo, self.history.can_redo)
        self.topbar.set_saved(not self.scene.dirty)
        self._update_window_title()

    def _refresh_all(self) -> None:
        self.viewport.refresh_scene()
        self.sidebar.set_scene(self.scene)
        self._sync_chrome()

    def _on_selection_changed(self, _ids: list) -> None:
        self.sidebar.sync_selection()
        self.viewport.context.set_selection(self.scene.selected)

    def _on_object_changed(self) -> None:
        self.sidebar.sync_properties()
        self.sidebar._sync_active_material()
        self._sync_chrome()

    def _on_structure_changed(self) -> None:
        self.sidebar.refresh()
        self._sync_chrome()

    def _on_tool_changed(self, tool: str) -> None:
        self.topbar.set_active_tool(tool)
        self.viewport.context.set_tool(tool)

    def _on_sidebar_select(self, obj_id: str, additive: bool) -> None:
        self.viewport.select_object_by_id(obj_id, additive)

    def _on_sidebar_visibility(self, obj_id: str) -> None:
        self.viewport.toggle_visibility(obj_id)

    def _on_sidebar_frame(self, obj_id: str) -> None:
        self.viewport.select_object_by_id(obj_id, False)
        self.viewport.frame_selection()

    def _sidebar_edit_started(self) -> None:
        self.viewport.cancel_fillet()
        if not self._history_edit_open:
            self.history.begin()
            self._history_edit_open = True

    def _sidebar_edited(self) -> None:
        self.viewport.update()
        self.scene.dirty = True
        self.topbar.set_saved(False)
        self.sidebar.sync_properties()

    def _sidebar_edit_finished(self) -> None:
        if self._history_edit_open:
            self.history.commit()
            self._history_edit_open = False
        self.viewport.update()
        self.sidebar.sync_properties()
        self._sync_chrome()

    # ------------------------------------------------------------------
    # Top actions
    # ------------------------------------------------------------------
    def _handle_top_action(self, action: str) -> None:
        if action == "duplicate":
            self.viewport.duplicate_selected()
        elif action == "material":
            self.sidebar.show_materials()
        elif action == "measure":
            self._measure()
        elif action == "pull":
            self.viewport.open_pull_panel()
        elif action == "sketch_extrude":
            self.viewport.extrude_selected_sketch()
        elif action == "fillet":
            self.viewport.open_fillet_panel()
        elif action == "chamfer":
            self.viewport.open_chamfer_panel()
        elif action == "shell":
            self.viewport.open_shell_panel()
        elif action == "split":
            self.viewport.open_split_panel()
        elif action == "hole":
            self.viewport.open_hole_panel()
        elif action == "sweep":
            self.viewport.open_sweep_panel()
        elif action == "combine":
            self.toast.show_message("布尔合并将在下一版加入。", "info", 3200)
        elif action == "text":
            self.viewport.open_text_panel()

    def _measure(self) -> None:
        selected = self.scene.selected
        if not selected:
            self.toast.show_message("请选择要测量的对象。", "info")
            return
        if len(selected) == 1:
            obj = selected[0]
            size = obj.mesh.size()
            factor = {"mm": 1.0, "cm": 10.0, "in": 25.4}[self.viewport.units]
            unit = self.viewport.units
            msg = (
                f"{obj.name}：{size[0] * obj.scale[0] / factor:.1f} × "
                f"{size[1] * obj.scale[1] / factor:.1f} × "
                f"{size[2] * obj.scale[2] / factor:.1f} {unit}"
            )
        else:
            lo = [math.inf, math.inf, math.inf]
            hi = [-math.inf, -math.inf, -math.inf]
            for obj in selected:
                a, b = obj.world_bounds()
                for i in range(3):
                    lo[i] = min(lo[i], a[i])
                    hi[i] = max(hi[i], b[i])
            msg = f"{len(selected)} 个对象 · 外框 {hi[0]-lo[0]:.1f} × {hi[1]-lo[1]:.1f} × {hi[2]-lo[2]:.1f} mm"
        self.toast.show_message(msg, "info", 4500)

    # ------------------------------------------------------------------
    # Files
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Automatic updates
    # ------------------------------------------------------------------
    def _init_updater(self) -> None:
        self.update_manager = UpdateManager(self)
        self.update_manager.update_available.connect(self._on_update_available)
        self.update_manager.check_complete.connect(self._on_update_check_complete)
        self.update_manager.check_failed.connect(self._on_update_check_failed)
        self.update_manager.progress.connect(self._on_update_progress)
        self.update_manager.download_ready.connect(self._on_update_ready)
        self.update_manager.download_failed.connect(self._on_update_failed)
        self._update_progress_dialog: QProgressDialog | None = None
        self._update_prompted_version: str | None = None
        self._manual_update_check = False
        headless = os.environ.get("QT_QPA_PLATFORM") in ("offscreen", "minimal")
        self._auto_update_enabled = not headless and os.environ.get("CUTMACKER_DISABLE_UPDATES") != "1"
        self._update_timer = QTimer(self)
        self._update_timer.setInterval(6 * 60 * 60 * 1000)
        self._update_timer.timeout.connect(lambda: self.update_manager.check(silent=True))
        if self._auto_update_enabled:
            QTimer.singleShot(4000, lambda: self.update_manager.check(silent=True))
            self._update_timer.start()

    def show_mcp_panel(self) -> None:
        McpPanel(self).exec()

    def check_updates_manual(self) -> None:
        self._manual_update_check = True
        self.toast.show_message("正在检查更新…", "info", 1600)
        self.update_manager.check(silent=False)

    def _on_update_check_complete(self, info: UpdateInfo | None) -> None:
        if self._manual_update_check and info is None:
            self.toast.show_message("当前已是最新版本", "success", 2200)
        self._manual_update_check = False

    def _on_update_check_failed(self, message: str) -> None:
        self._manual_update_check = False
        self._show_update_network_failure("检查更新失败", message)

    def _on_update_available(self, info: UpdateInfo) -> None:
        if self._update_prompted_version == info.version:
            return
        self._update_prompted_version = info.version
        size = info.asset_size / (1024 * 1024)
        box = QMessageBox(self)
        box.setWindowTitle("发现新版本")
        box.setText(f"Cut-Macker {info.version} 已经发布")
        extra = f"当前版本 {__import__('cutmacker').__version__}  ·  安装包约 {size:.1f} MB"
        if not getattr(sys, "frozen", False):
            extra += "\n当前为源码运行模式，下载后会打开更新包所在文件夹。"
        box.setInformativeText(extra + "\n\n更新会重启应用，请先保存当前项目。")
        notes = (info.notes or "").strip()
        if notes:
            box.setDetailedText(notes[:4000])
        download = box.addButton("下载并安装", QMessageBox.ButtonRole.AcceptRole)
        later = box.addButton("稍后", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(download)
        box.exec()
        if box.clickedButton() is not download:
            return
        if not self._maybe_save():
            return
        self._start_update_download(info)

    def _start_update_download(self, info: UpdateInfo) -> None:
        dialog = QProgressDialog("正在下载更新…", "取消", 0, 100, self)
        dialog.setWindowTitle(f"下载 Cut-Macker {info.version}")
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.canceled.connect(self.update_manager.cancel_download)
        self._update_progress_dialog = dialog
        dialog.show()
        self.update_manager.download(info)

    def _on_update_progress(self, done: int, total: int) -> None:
        dialog = self._update_progress_dialog
        if dialog is None:
            return
        if total > 0:
            dialog.setMaximum(100)
            dialog.setValue(min(100, int(done * 100 / total)))
            dialog.setLabelText(f"正在下载更新… {done / 1048576:.1f} / {total / 1048576:.1f} MB")
        else:
            dialog.setMaximum(0)
            dialog.setLabelText(f"正在下载更新… {done / 1048576:.1f} MB")

    def _on_update_failed(self, message: str) -> None:
        dialog = self._update_progress_dialog
        self._update_progress_dialog = None
        if dialog is not None:
            dialog.close()
        self._show_update_network_failure("更新失败", message)

    def _show_update_network_failure(self, title: str, message: str) -> None:
        """Offer a manual download when GitHub / mirrors are unreachable."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(title)
        box.setText("无法连接更新服务器。")
        box.setInformativeText(f"{message}\n\n可以稍后重试，或到官网手动下载安装包。")
        manual = box.addButton("打开官网下载", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("关闭", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is manual:
            QDesktopServices.openUrl(QUrl(f"{HOME_URL}/download.html"))

    def _on_update_ready(self, payload) -> None:
        dialog = self._update_progress_dialog
        self._update_progress_dialog = None
        if dialog is not None:
            dialog.close()
        archive, info = payload
        ok, message = install_update(archive, info)
        if ok:
            self.toast.show_message(message, "success", 4000)
            QTimer.singleShot(700, QApplication.quit)
        else:
            QMessageBox.information(
                self,
                "更新包已下载",
                f"{message}\n\n文件：{archive}\n\n你也可以从 {info.page_url} 手动下载。",
            )

    def _maybe_save(self) -> bool:
        if not self.scene.dirty or not self.scene.objects:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("保存修改")
        box.setText("当前项目有未保存的修改。")
        box.setInformativeText("是否先保存再继续？")
        box.setStandardButtons(
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel
        )
        box.setDefaultButton(QMessageBox.StandardButton.Save)
        for button, text in (
            (box.button(QMessageBox.StandardButton.Save), "保存"),
            (box.button(QMessageBox.StandardButton.Discard), "不保存"),
            (box.button(QMessageBox.StandardButton.Cancel), "取消"),
        ):
            if button is not None:
                button.setText(text)
        result = box.exec()
        if result == QMessageBox.StandardButton.Save:
            return self.save_project()
        return result == QMessageBox.StandardButton.Discard

    def new_project(self) -> None:
        if not self._maybe_save():
            return
        self._replace_scene(Scene(), path=None)
        self.toast.show_message("已新建空白画布", "info")

    def load_sample(self) -> None:
        if not self._maybe_save():
            return
        self._replace_scene(build_sample_scene(), path=None)
        self.toast.show_message("已加载薰衣草多肉示例", "success")

    def _replace_scene(self, scene: Scene, path: str | None) -> None:
        self.scene = scene
        self.history = History(scene)
        self._history_edit_open = False
        self.path = path
        self.viewport.set_history(self.history)
        self.viewport.set_scene(scene)
        self.sidebar.set_scene(scene)
        self.viewport.context.set_selection([])
        self._sync_chrome()
        self.sidebar.sync_selection()
        self.topbar.set_saved(not scene.dirty)
        self._update_window_title()
        QTimer.singleShot(30, lambda: self.viewport.fit_view(animate=True))

    def open_project(self) -> None:
        if not self._maybe_save():
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "打开项目",
            str(Path.home()),
            "Cut-Macker 项目 (*.cutm);;所有文件 (*)",
        )
        if not path:
            return
        try:
            scene = Scene.open(path)
        except Exception as exc:
            QMessageBox.critical(self, "打开失败", f"无法打开该项目。\n\n{exc}")
            return
        scene.dirty = False
        self._replace_scene(scene, path=path)
        self.toast.show_message(f"已打开 {Path(path).name}", "success")

    def save_project(self) -> bool:
        if not self.path:
            return self.save_project_as()
        return self._save_to(self.path)

    def save_project_as(self) -> bool:
        suggested = f"{self.scene.name or '未命名'}.cutm"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存项目",
            str(Path.home() / suggested),
            "Cut-Macker 项目 (*.cutm)",
        )
        if not path:
            return False
        if not path.lower().endswith(".cutm"):
            path += ".cutm"
        return self._save_to(path)

    def _save_to(self, path: str) -> bool:
        try:
            self.scene.save(path)
        except Exception as exc:
            QMessageBox.critical(self, "保存失败", f"无法保存项目。\n\n{exc}")
            return False
        self.path = path
        self.scene.dirty = False
        self._sync_chrome()
        self.sidebar.refresh()
        self.toast.show_message(f"已保存 {Path(path).name}", "success")
        return True

    def export_stl_file(self) -> None:
        if not self.scene.objects:
            self.toast.show_message("当前没有可导出的对象。", "info")
            return
        suggested = f"{self.scene.name or '模型'}.stl"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出 STL",
            str(Path.home() / suggested),
            "STL 网格 (*.stl)",
        )
        if not path:
            return
        if not path.lower().endswith(".stl"):
            path += ".stl"
        try:
            count = export_stl(self.scene, path)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"无法导出 STL。\n\n{exc}")
            return
        self.toast.show_message(f"STL 已导出 · {count:,} 个三角面", "success", 3800)

    def undo(self) -> None:
        if self.history.undo():
            self.viewport.refresh_scene()
            self.sidebar.refresh()
            self._sync_chrome()
            self.toast.show_message("撤销", "info", 1100)

    def redo(self) -> None:
        if self.history.redo():
            self.viewport.refresh_scene()
            self.sidebar.refresh()
            self._sync_chrome()
            self.toast.show_message("重做", "info", 1100)

    # ------------------------------------------------------------------
    # Window behavior
    # ------------------------------------------------------------------
    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        QTimer.singleShot(0, self._apply_window_shape)

    def toggle_sidebar(self) -> None:
        self._sidebar_visible = not self._sidebar_visible
        self.sidebar.setVisible(self._sidebar_visible)
        self.viewport.set_right_corner_rounded(not self._sidebar_visible)
        if self._sidebar_visible:
            self.toast.show_message("已显示设计面板", "info", 1000)
        else:
            self.toast.show_message(f"设计面板已隐藏 · 按 {MOD}\\ 重新显示", "info", 2200)

    def _apply_window_shape(self) -> None:
        maximized = self.isMaximized() or self.isFullScreen()
        radius = 0 if maximized else 16
        if hasattr(self, "titlebar"):
            self.titlebar.set_corner_radius(radius)
            self.titlebar.set_maximized(maximized)
        if hasattr(self, "viewport"):
            self.viewport.set_corner_radius(radius)
        if hasattr(self, "sidebar"):
            self.sidebar.set_corner_radius(radius)
        if hasattr(self, "border"):
            self.border.set_corner_radius(radius)
            self.border.setVisible(not maximized)
            self.border.setGeometry(self._central.rect())
            self.border.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "grip"):
            self.grip.move(self.width() - 22, self.height() - 22)
            self.grip.raise_()
        if hasattr(self, "border"):
            self.border.setGeometry(self._central.rect())
            self.border.raise_()
        if hasattr(self, "toast") and self.toast.isVisible():
            self.toast.move((self.width() - self.toast.width()) // 2, 54)
        if not self._initial_fit_done and self.viewport.width() > 100:
            self._initial_fit_done = True
            QTimer.singleShot(40, lambda: self.viewport.fit_view(animate=False))

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            QTimer.singleShot(0, self._apply_window_shape)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._apply_window_shape()
        if not self._initial_fit_done:
            self._initial_fit_done = True
            QTimer.singleShot(40, lambda: self.viewport.fit_view(animate=False))

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.scene.dirty and self.scene.objects and not self._maybe_save():
            event.ignore()
            return
        event.accept()
        QApplication.quit()
