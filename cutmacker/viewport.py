"""Interactive lavender 3D viewport and its floating controls."""

from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass
from typing import Callable

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme

MOD = "⌘" if sys.platform == "darwin" else "Ctrl"
DEL = "⌫" if sys.platform == "darwin" else "Del"
from .build import apply_feature, record
from .chamfer import build_chamfered_box, inspect_chamfer
from .chamfer_panel import ChamferPanel
from .csg import boolean_mesh
from .feature_panels import HolePanel, SweepPanel
from .fillet import FilletInfo, build_rounded_mesh, inspect_mesh
from .fillet_panel import FilletPanel
from .geometry import (
    DEFAULT_OBJECT_COLOR,
    Mesh,
    Object3D,
    Scene,
    Vec3,
    clamp,
    new_id,
    v_add,
    v_cross,
    v_dot,
    v_mul,
    v_norm,
    v_sub,
)
from .pattern_panel import PatternPanel
from .pull import pull_info, pull_object
from .pull_panel import PullPanel
from .params import ParameterSet
from .patterns import aligned_positions, circular_copies, mirrored_copies, rectangular_copies, selection_center
from .loft import loft_profiles
from .loft_panel import LoftPanel
from .renderer import Camera, SceneRenderer
from .revolve import revolve_profile
from .shell import build_shell, shell_limits
from .shell_panel import ShellPanel
from .sketch import (
    SketchProfile,
    circle_profile,
    ensure_ccw,
    extrude_profile,
    make_sketch_object,
    polygon_profile,
    profiles_from_sketch_object,
    rectangle_profile,
    sketch_world_contours,
    sketch_world_profiles,
)
from .sketch_extrude_panel import SketchExtrudePanel
from .sketch_toolbar import SketchToolbar
from .split import split_object
from .split_panel import SplitPanel
from .text import build_text_mesh
from .text_panel import TextPanel
from .widgets import ColorDot, IconButton, Separator

UNIT_FACTORS = {"mm": 1.0, "cm": 10.0, "in": 25.4}


def _fmt_number(value: float, decimals: int = 1) -> str:
    if abs(value - round(value)) < 0.05:
        return str(int(round(value)))
    return f"{value:.{decimals}f}".rstrip("0").rstrip(".")


def _ray_box(origin: Vec3, direction: Vec3, lo: Vec3, hi: Vec3) -> bool:
    tmin, tmax = -1e30, 1e30
    for i in range(3):
        if abs(direction[i]) < 1e-9:
            if origin[i] < lo[i] or origin[i] > hi[i]:
                return False
            continue
        t1 = (lo[i] - origin[i]) / direction[i]
        t2 = (hi[i] - origin[i]) / direction[i]
        if t1 > t2:
            t1, t2 = t2, t1
        tmin = max(tmin, t1)
        tmax = min(tmax, t2)
        if tmin > tmax:
            return False
    return tmax >= 0


def _ray_triangle(origin: Vec3, direction: Vec3, a: Vec3, b: Vec3, c: Vec3) -> float | None:
    edge1 = v_sub(b, a)
    edge2 = v_sub(c, a)
    h = v_cross(direction, edge2)
    det = v_dot(edge1, h)
    if abs(det) < 1e-8:
        return None
    inv = 1.0 / det
    s = v_sub(origin, a)
    u = v_dot(s, h) * inv
    if u < 0.0 or u > 1.0:
        return None
    q = v_cross(s, edge1)
    v = v_dot(direction, q) * inv
    if v < 0.0 or u + v > 1.0:
        return None
    t = v_dot(edge2, q) * inv
    return t if t > 1e-5 else None


# ---------------------------------------------------------------------------
# Overlay: view cube
# ---------------------------------------------------------------------------


class ViewCube(QWidget):
    view_requested = pyqtSignal(str)
    projection_toggled = pyqtSignal()

    def __init__(self, camera: Camera, renderer: SceneRenderer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.camera = camera
        self.renderer = renderer
        self._faces: list[tuple[QPolygonF, str]] = []
        self._cube_rect = QRectF()
        self._pill_rect = QRectF()
        self._hovered = False
        self.setFixedSize(126, 146)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("点击方块表面切换视图，点击下方文字切换投影方式")

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._cube_rect = QRectF(0, 0, self.width(), self.height() - 28)
        self._faces = self.renderer.paint_view_cube(p, self._cube_rect, self.camera)

        # Projection label beneath the cube.
        label = "正交" if self.camera.ortho else "透视"
        font = theme.font(9, QFont.Weight.Medium)
        fm = QFontMetricsF(font)
        width = fm.horizontalAdvance(label) + 18
        self._pill_rect = QRectF(self.width() / 2 - width / 2, self.height() - 22, width, 20)
        p.setPen(QColor(theme.TEXT_SOFT if self._hovered else theme.MUTED))
        p.setFont(font)
        p.drawText(
            QRectF(self._pill_rect.left(), self._pill_rect.top(), self._pill_rect.width() - 12, self._pill_rect.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label,
        )
        icons.draw_icon(
            p,
            "chevron_down",
            theme.MUTED,
            QRectF(self._pill_rect.right() - 11, self._pill_rect.top() + 5, 9, 10),
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        if self._pill_rect.contains(pos):
            self.projection_toggled.emit()
            return
        center = self._cube_rect.center()
        local = QPointF(pos.x() - center.x(), pos.y() - center.y())
        for poly, label in reversed(self._faces):
            if poly.containsPoint(local, Qt.FillRule.WindingFill):
                self.view_requested.emit(label)
                return
        event.accept()

    def refresh(self) -> None:
        self.update()


# ---------------------------------------------------------------------------
# Overlay: vertical view toolbar
# ---------------------------------------------------------------------------


class ViewToolbar(QFrame):
    nav_tool_requested = pyqtSignal(str)
    fit_requested = pyqtSignal()
    display_requested = pyqtSignal()
    shadows_toggled = pyqtSignal(bool)
    grid_toggled = pyqtSignal(bool)
    snap_toggled = pyqtSignal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(theme.px(44))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._nav_buttons: dict[str, IconButton] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(2)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        for icon, tool, tip in [
            ("pan", "pan", "平移视图：拖动"),
            ("orbit", "orbit", "环绕视图：拖动"),
            ("zoom", "zoom", "缩放视图：上下拖动"),
        ]:
            btn = IconButton(icon, size=32, icon_size=18, tooltip=tip, checkable=True)
            btn.clicked.connect(lambda _checked=False, t=tool: self.nav_tool_requested.emit(t))
            layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
            self._nav_buttons[tool] = btn
            self._nav_group.addButton(btn)

        self.fit_btn = IconButton("fit", size=32, icon_size=18, tooltip="适配全部对象  (F)")
        self.fit_btn.clicked.connect(self.fit_requested)
        layout.addWidget(self.fit_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        sep = QWidget()
        sep.setFixedHeight(9)
        sep.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        layout.addWidget(sep)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.BORDER};")
        layout.addWidget(line)

        self.display_btn = IconButton("display", size=32, icon_size=18, tooltip="显示模式：材质与轮廓")
        self.display_btn.clicked.connect(self.display_requested)
        layout.addWidget(self.display_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.shadows_btn = IconButton("sun", size=32, icon_size=18, tooltip="柔和阴影", checkable=True)
        self.shadows_btn.setChecked(True)
        self.shadows_btn.toggled.connect(self.shadows_toggled)
        layout.addWidget(self.shadows_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.grid_btn = IconButton("grid", size=32, icon_size=18, tooltip="显示网格  (G)", checkable=True)
        self.grid_btn.setChecked(True)
        self.grid_btn.toggled.connect(self.grid_toggled)
        layout.addWidget(self.grid_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.snap_btn = IconButton("snap", size=32, icon_size=18, tooltip="网格吸附", checkable=True)
        self.snap_btn.setChecked(True)
        self.snap_btn.toggled.connect(self.snap_toggled)
        layout.addWidget(self.snap_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        self.setFixedHeight(theme.px(6 + 6 + 8 * 32 + 9 + 9 * 2 + 2))

    def set_nav_tool(self, tool: str) -> None:
        for name, btn in self._nav_buttons.items():
            btn.setChecked(name == tool)

    def clear_nav(self) -> None:
        self._nav_group.setExclusive(False)
        for btn in self._nav_buttons.values():
            btn.setChecked(False)
        self._nav_group.setExclusive(True)

    def set_display_mode(self, mode: str) -> None:
        labels = {
            "outlined": "材质与轮廓",
            "shaded": "仅材质",
            "wireframe": "线框",
        }
        self.display_btn.setToolTip(f"显示模式：{labels.get(mode, mode)}")
        self.display_btn.set_icon_name("wireframe" if mode == "wireframe" else "display")

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawRoundedRect(rect, 4, 4)


# ---------------------------------------------------------------------------
# Overlay: chips and hint
# ---------------------------------------------------------------------------


class OverlayChip(QAbstractButton):
    def __init__(self, key: str, value: str, parent: QWidget | None = None, width: int = 94) -> None:
        super().__init__(parent)
        self._key = key
        self._value = value
        self._hovered = False
        self.setFixedSize(width, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_value(self, value: str) -> None:
        self._value = value
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.CHIP_BORDER), 1))
        p.setBrush(QColor(255, 255, 255, 230 if self._hovered else 204))
        p.drawRoundedRect(rect, 3, 3)
        p.setFont(theme.font(9, QFont.Weight.Normal))
        p.setPen(QColor(theme.MUTED))
        p.drawText(
            QRectF(8, 0, 30, self.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._key,
        )
        p.setFont(theme.font(9.2, QFont.Weight.Medium))
        p.setPen(QColor(theme.TEXT))
        p.drawText(
            QRectF(35, 0, self.width() - 49, self.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._value,
        )
        icons.draw_icon(p, "chevron_down", theme.MUTED, QRectF(self.width() - 15, 8, 9, 10))


class HintPill(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = "右键拖动环绕  ·  中键平移  ·  滚轮缩放"
        self.setFixedHeight(23)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedWidth(360)

    def set_text(self, text: str) -> None:
        self._text = text
        fm = QFontMetricsF(theme.font(9.6, QFont.Weight.Normal))
        self.setFixedWidth(int(fm.horizontalAdvance(text)) + 38)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        icons.draw_icon(p, "orbit", theme.MUTED, QRectF(2, 5, 13, 13))
        p.setPen(QColor(theme.MUTED))
        p.setFont(theme.font(9.6, QFont.Weight.Normal))
        p.drawText(
            QRectF(21, 0, self.width() - 22, self.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._text,
        )


class HiddenHint(QWidget):
    """Invisible placeholder retained for code paths that used the old hint."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(0, 0)
        self.hide()

    def set_text(self, _text: str) -> None:
        return

    def show(self) -> None:
        super().setVisible(False)

    def setVisible(self, _visible: bool) -> None:
        super().setVisible(False)


# ---------------------------------------------------------------------------
# Overlay: contextual toolbar
# ---------------------------------------------------------------------------


class ContextToolbar(QFrame):
    transform_requested = pyqtSignal(str)
    fillet_requested = pyqtSignal()
    sketch_extrude_requested = pyqtSignal()
    pattern_requested = pyqtSignal()
    align_requested = pyqtSignal(str)
    duplicate_requested = pyqtSignal()
    delete_requested = pyqtSignal()
    material_requested = pyqtSignal()
    export_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedHeight(theme.px(44))
        self.setFixedWidth(theme.px(620))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 5, 9, 5)
        layout.setSpacing(2)

        self.dot = ColorDot(theme.ACCENT, 9)
        layout.addWidget(self.dot)
        self.name = QLabel("对象")
        self.name.setStyleSheet(f"color: {theme.TEXT}; background: transparent; font-size: {theme.fs(11.5)}; font-weight: 600;")
        self.name.setFixedWidth(120)
        layout.addWidget(self.name)
        layout.addWidget(self._sep())

        self.tool_buttons: dict[str, IconButton] = {}
        for icon, tool, tip in [
            ("move", "move", "移动  (M)"),
            ("rotate", "rotate", "旋转  (R)"),
            ("scale", "scale", "缩放  (S)"),
        ]:
            btn = IconButton(icon, size=31, icon_size=18, tooltip=tip, checkable=True)
            btn.clicked.connect(lambda _checked=False, t=tool: self.transform_requested.emit(t))
            layout.addWidget(btn)
            self.tool_buttons[tool] = btn
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for btn in self.tool_buttons.values():
            self._group.addButton(btn)

        layout.addWidget(self._sep())
        self.sketch_extrude_btn = IconButton("pull", size=31, icon_size=18, tooltip="拉伸选中的草图")
        self.sketch_extrude_btn.clicked.connect(self.sketch_extrude_requested)
        layout.addWidget(self.sketch_extrude_btn)
        self.fillet_btn = IconButton("fillet", size=31, icon_size=18, tooltip="圆角：将锐边倒圆")
        self.fillet_btn.clicked.connect(self.fillet_requested)
        layout.addWidget(self.fillet_btn)
        self.pattern_btn = IconButton("pattern", size=31, icon_size=18, tooltip="图案：矩形阵列 / 圆周阵列 / 镜像")
        self.pattern_btn.clicked.connect(self.pattern_requested)
        layout.addWidget(self.pattern_btn)
        self.align_btn = IconButton("align", size=31, icon_size=18, tooltip="对齐选中对象")
        self._align_menu = QMenu(self)
        for axis_title, axis, actions in [
            ("水平（X）", 0, [("左对齐", "min"), ("水平居中", "center"), ("右对齐", "max")]),
            ("垂直（Y）", 1, [("底部对齐", "min"), ("垂直居中", "center"), ("顶部对齐", "max")]),
            ("深度（Z）", 2, [("后对齐", "min"), ("深度居中", "center"), ("前对齐", "max")]),
        ]:
            sub = self._align_menu.addMenu(axis_title)
            for label, mode in actions:
                act = sub.addAction(label)
                act.triggered.connect(lambda _checked=False, a=axis, m=mode: self.align_requested.emit(f"{a}:{m}"))
        self.align_btn.clicked.connect(self._show_align_menu)
        layout.addWidget(self.align_btn)
        layout.addWidget(self._sep())
        self.duplicate_btn = IconButton("duplicate", size=31, icon_size=18, tooltip=f"复制  ({MOD}D)")
        self.duplicate_btn.clicked.connect(self.duplicate_requested)
        layout.addWidget(self.duplicate_btn)
        self.delete_btn = IconButton("trash", size=31, icon_size=18, tooltip=f"删除  ({DEL})")
        self.delete_btn.clicked.connect(self.delete_requested)
        layout.addWidget(self.delete_btn)
        layout.addWidget(self._sep())
        self.material_btn = IconButton("material", size=31, icon_size=18, tooltip="材质")
        self.material_btn.clicked.connect(self.material_requested)
        layout.addWidget(self.material_btn)
        self.export_btn = IconButton("export", size=31, icon_size=18, tooltip="导出 STL")
        self.export_btn.clicked.connect(self.export_requested)
        layout.addWidget(self.export_btn)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(14)
        shadow.setOffset(0, 3)
        shadow.setColor(QColor(53, 38, 82, 32))
        self.setGraphicsEffect(shadow)
        self.hide()

    def _sep(self) -> Separator:
        sep = Separator()
        sep.setFixedHeight(22)
        return sep

    def _show_align_menu(self) -> None:
        self._align_menu.exec(
            self.align_btn.mapToGlobal(QPoint(self.align_btn.width() // 2, self.align_btn.height()))
        )

    def set_selection(self, objects: list[Object3D]) -> None:
        if not objects:
            self.hide()
            return
        self.sketch_extrude_btn.setVisible(len(objects) == 1 and objects[0].mesh.kind == "sketch")
        if len(objects) == 1:
            obj = objects[0]
            name = obj.name
            fm = QFontMetricsF(self.name.font())
            self.name.setText(fm.elidedText(name, Qt.TextElideMode.ElideRight, 114))
            self.name.setToolTip(name)
            self.dot.set_color(obj.color)
            self.dot.show()
        else:
            self.name.setText(f"{len(objects)} 个对象")
            self.name.setToolTip("")
            self.dot.hide()
        self.show()
        self.raise_()

    def set_tool(self, tool: str) -> None:
        for name, btn in self.tool_buttons.items():
            btn.setChecked(name == tool)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor(255, 255, 255, 248))
        p.drawRoundedRect(rect, 5, 5)


@dataclass
class _FilletSession:
    obj: Object3D
    original_mesh: Mesh
    info: FilletInfo
    current_radius: float = 0.0


# ---------------------------------------------------------------------------
# Viewport
# ---------------------------------------------------------------------------


class Viewport(QWidget):
    selection_changed = pyqtSignal(list)
    object_changed = pyqtSignal()
    structure_changed = pyqtSignal()
    tool_changed = pyqtSignal(str)
    material_panel_requested = pyqtSignal()
    export_requested = pyqtSignal()
    toast_requested = pyqtSignal(str, str)
    units_changed = pyqtSignal(str)
    sketch_mode_changed = pyqtSignal(bool)

    def __init__(self, scene: Scene, history=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.scene = scene
        self.history = history
        self.camera = Camera()
        self.renderer = SceneRenderer()
        self._transform_tool = "select"
        self._nav_tool = ""
        self._action: str | None = None
        self._last_pos = QPointF()
        self._press_pos = QPointF()
        self._moved = False
        self._history_open = False
        self._press_ground: Vec3 | None = None
        self._initial_positions: dict[str, Vec3] = {}
        self._initial_rotations: dict[str, Vec3] = {}
        self._initial_scales: dict[str, Vec3] = {}
        self._initial_distance = 0.0
        self._axis_drag = None
        self._axis_drag_index = -1
        self._sketch_pull_drag = None
        self._sketch_pull_height = 0.0
        self._snap_enabled = True
        self._snap_step = 1.0
        self._units = "mm"
        self._hover_obj: Object3D | None = None
        self._corner_radius = 12
        self._right_corner_rounded = False
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(15)
        self._anim_timer.timeout.connect(self._animate_step)
        self._anim_start = 0.0
        self._anim_from = (0.0, 0.0, 0.0, (0.0, 0.0, 0.0))
        self._anim_to = (0.0, 0.0, 0.0, (0.0, 0.0, 0.0))
        self._anim_duration = 0.3
        self._fillet_session: _FilletSession | None = None
        self._fillet_panel: FilletPanel | None = None
        self._pattern_panel: PatternPanel | None = None
        self._shell_panel: ShellPanel | None = None
        self._chamfer_panel: ChamferPanel | None = None
        self._hole_panel: HolePanel | None = None
        self._sweep_panel: SweepPanel | None = None
        self._sweep_profile: SketchProfile | None = None
        self._text_panel: TextPanel | None = None
        self._split_panel: SplitPanel | None = None
        self._pull_panel: PullPanel | None = None
        self._loft_panel: LoftPanel | None = None
        self._sketch_extrude_panel: SketchExtrudePanel | None = None
        self._fillet_timer = QTimer(self)
        self._fillet_timer.setSingleShot(True)
        self._fillet_timer.setInterval(35)
        self._fillet_timer.timeout.connect(self._update_fillet_preview)
        self._pending_fillet_radius = 0.0
        self._sketch_mode = False
        self._sketch_tool = "rectangle"
        self._sketch_start: tuple[float, float] | None = None
        self._sketch_points: list[tuple[float, float]] = []
        self._sketch_cursor: tuple[float, float] | None = None
        self._sketch_profiles: list[SketchProfile] = []
        self._sketch_cache: QPixmap | None = None
        self._sketch_cache_key = None
        self._sketch_dragging = False
        self._sketch_drag_moved = False
        self._sketch_press_pos = QPointF()
        self._sketch_committed = False
        self._active_sketch_id: str | None = None
        self._repaint_timer = QTimer(self)
        self._repaint_timer.setSingleShot(True)
        self._repaint_timer.setInterval(16)
        self._repaint_timer.timeout.connect(self.update)
        self._interaction_timer = QTimer(self)
        self._interaction_timer.setSingleShot(True)
        self._interaction_timer.setInterval(150)
        self._interaction_timer.timeout.connect(self._finish_interaction)
        self._interacting = False
        self._build_overlays()

    # ------------------------------------------------------------------
    def _build_overlays(self) -> None:
        self.view_cube = ViewCube(self.camera, self.renderer, self)
        self.view_cube.view_requested.connect(self.set_standard_view)
        self.view_cube.projection_toggled.connect(self.toggle_projection)

        self.view_toolbar = ViewToolbar(self)
        self.view_toolbar.nav_tool_requested.connect(self.set_nav_tool)
        self.view_toolbar.fit_requested.connect(self.fit_view)
        self.view_toolbar.display_requested.connect(self.cycle_display_mode)
        self.view_toolbar.shadows_toggled.connect(self._set_shadows)
        self.view_toolbar.grid_toggled.connect(self._set_grid)
        self.view_toolbar.snap_toggled.connect(self._set_snap)

        self.snap_chip = OverlayChip("吸附", "1 mm", self, theme.px(92))
        self.snap_chip.clicked.connect(self._show_snap_menu)
        self.units_chip = OverlayChip("单位", "mm", self, theme.px(82))
        self.units_chip.clicked.connect(self._show_units_menu)
        self.hint = HiddenHint(self)
        self.hint.set_text(self._default_hint())

        self.context = ContextToolbar(self)
        self.context.transform_requested.connect(self.set_transform_tool)
        self.context.fillet_requested.connect(self.open_fillet_panel)
        self.context.sketch_extrude_requested.connect(self.open_sketch_extrude_panel)
        self.context.pattern_requested.connect(self.open_pattern_panel)
        self.context.align_requested.connect(self.align_selected)
        self.context.duplicate_requested.connect(self.duplicate_selected)
        self.context.delete_requested.connect(self.delete_selected)
        self.context.material_requested.connect(self.material_panel_requested)
        self.context.export_requested.connect(self.export_requested)

        self.sketch_bar = SketchToolbar(self)
        self.sketch_bar.tool_changed.connect(self._set_sketch_tool)
        self.sketch_bar.extrude_requested.connect(self._extrude_sketch)
        self.sketch_bar.revolve_requested.connect(self._revolve_sketch)
        self.sketch_bar.loft_requested.connect(self.open_loft_panel)
        self.sketch_bar.exit_requested.connect(self.exit_sketch_mode)
        self.sketch_bar.hide()

        self._update_snap_chip()

    # ------------------------------------------------------------------
    # Scene management
    # ------------------------------------------------------------------
    def set_scene(self, scene: Scene) -> None:
        self.cancel_fillet()
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self._close_pull_panel()
        self.exit_sketch_mode()
        self.scene = scene
        self._migrate_legacy_sketches()
        self.renderer.invalidate_cache()
        self.renderer.hover_id = None
        self.context.hide()
        self._sync_selection()
        self.update()

    def set_history(self, history) -> None:
        self.history = history

    def refresh_scene(self, *, fit: bool = False) -> None:
        self._sync_selection()
        self.update()
        self.context.set_selection(self.scene.selected)
        if fit:
            self.fit_view(animate=False)

    def _sync_selection(self) -> None:
        self.context.set_selection(self.scene.selected)
        if self.scene.selected:
            self.context.show()
        else:
            self.context.hide()
        # Keep the bottom edge clean when the contextual toolbar is present.
        self.hint.setVisible(not self.scene.selected)

    def _notify_selection(self) -> None:
        if self._pattern_panel is not None:
            self._close_pattern_panel()
        if self._shell_panel is not None:
            self._close_shell_panel()
        if self._chamfer_panel is not None:
            self._close_chamfer_panel()
        if self._text_panel is not None:
            self._close_text_panel()
        if self._split_panel is not None:
            self._close_split_panel()
        if self._pull_panel is not None:
            self._close_pull_panel()
        if self._loft_panel is not None:
            self._close_loft_panel()
        if self._sketch_extrude_panel is not None:
            self._close_sketch_extrude_panel()
        if self._fillet_session is not None:
            selected = self.scene.selected
            if len(selected) != 1 or selected[0].id != self._fillet_session.obj.id:
                self.cancel_fillet()
        self._sync_selection()
        self.selection_changed.emit([o.id for o in self.scene.selected])
        self.update()

    # ------------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------------
    def set_transform_tool(self, tool: str) -> None:
        if tool not in ("select", "move", "rotate", "scale"):
            tool = "select"
        if self._sketch_mode:
            self.exit_sketch_mode()
        if self._fillet_panel is not None:
            self.cancel_fillet()
        self._transform_tool = tool
        self.renderer.active_tool = tool
        self._nav_tool = ""
        self.view_toolbar.clear_nav()
        if tool != "select":
            self.setCursor(Qt.CursorShape.SizeAllCursor if tool == "move" else Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        self.context.set_tool(tool)
        self.hint.set_text(self._default_hint())
        self.tool_changed.emit(tool)
        self.update()

    def set_nav_tool(self, tool: str) -> None:
        if self._nav_tool == tool:
            tool = ""
        self._nav_tool = tool
        self.view_toolbar.set_nav_tool(tool)
        if tool:
            self.context.set_tool("")
            cursors = {
                "pan": Qt.CursorShape.OpenHandCursor,
                "orbit": Qt.CursorShape.OpenHandCursor,
                "zoom": Qt.CursorShape.SizeVerCursor,
            }
            self.setCursor(cursors.get(tool, Qt.CursorShape.ArrowCursor))
        else:
            self.set_transform_tool(self._transform_tool)
        hint = {
            "pan": "平移视图：拖动以移动相机",
            "orbit": "环绕视图：拖动以绕模型旋转",
            "zoom": "缩放视图：上下拖动",
        }.get(tool)
        self.hint.set_text(hint or self._default_hint())

    def _default_hint(self) -> str:
        if self._transform_tool == "move":
            return "拖动选择框移动  ·  方向键微调  ·  Esc 结束"
        if self._transform_tool == "rotate":
            return "左右拖动旋转  ·  Esc 结束"
        if self._transform_tool == "scale":
            return "上下拖动缩放  ·  Esc 结束"
        return "右键拖动环绕  ·  中键平移  ·  滚轮缩放"

    def _schedule_repaint(self) -> None:
        if not self._repaint_timer.isActive():
            self._repaint_timer.start()

    def _begin_interaction(self) -> None:
        self.renderer.options.interactive = True
        self._interacting = True
        self._interaction_timer.start()

    def _finish_interaction(self) -> None:
        if not self._interacting:
            return
        self._interacting = False
        self.renderer.options.interactive = False
        self._sketch_cache = None
        self._sketch_cache_key = None
        self.update()

    # ------------------------------------------------------------------
    # Sketch mode
    # ------------------------------------------------------------------
    def enter_sketch_mode(self) -> None:
        if self._sketch_mode:
            self.sketch_bar.show()
            self.sketch_bar.raise_()
            return
        self.cancel_fillet()
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self._transform_tool = "select"
        self.renderer.active_tool = "select"
        self._nav_tool = ""
        self.view_toolbar.clear_nav()
        self.scene.selected_ids.clear()
        self._notify_selection()
        self.context.hide()
        self._sketch_mode = True
        self._transform_tool = "select"
        self.renderer.active_tool = "select"
        self.tool_changed.emit("select")
        self._sketch_tool = "rectangle"
        self._sketch_start = None
        self._sketch_points = []
        self._sketch_cursor = None
        self._sketch_profiles = []
        self._sketch_cache = None
        self._sketch_cache_key = None
        self._sketch_dragging = False
        self._sketch_drag_moved = False
        self._sketch_committed = False
        self._active_sketch_id = None
        self.sketch_bar.set_tool("rectangle")
        self.sketch_bar.set_profiles_ready(False)
        self.renderer.options.show_empty_state = False
        self.sketch_bar.show()
        self.sketch_bar.raise_()
        self.sketch_bar.setFocus()
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.hint.setVisible(True)
        self._update_sketch_hint()
        self.sketch_mode_changed.emit(True)
        self.setFocus()
        self.update()

    def _migrate_legacy_sketches(self) -> None:
        entries = list(getattr(self.scene, "sketches", []))
        if not entries:
            return
        counter = sum(1 for o in self.scene.objects if o.mesh.kind == "sketch") + 1
        for entry in entries:
            profiles: list[SketchProfile] = []
            for raw in entry.get("profiles", []):
                pts = [(float(p[0]), float(p[1])) for p in raw.get("points", []) if len(p) >= 2]
                if len(pts) >= 3:
                    profiles.append(SketchProfile(pts, raw.get("kind", "polyline"), True, raw.get("label", "轮廓")))
            if not profiles:
                continue
            obj = make_sketch_object(profiles, self.scene.next_name(entry.get("name", f"草图 {counter}")))
            obj.visible = bool(entry.get("visible", True))
            self.scene.add(obj, select=False)
            counter += 1
        self.scene.sketches.clear()
        self.scene.dirty = True

    def _persist_sketch(self) -> bool:
        if self._sketch_committed or not self._sketch_profiles:
            return False
        count = sum(1 for o in self.scene.objects if o.mesh.kind == "sketch") + 1
        obj = make_sketch_object(self._sketch_profiles, self.scene.next_name(f"草图 {count}"))
        self.scene.add(obj, select=False)
        self._active_sketch_id = obj.id
        self._sketch_committed = True
        self.scene.dirty = True
        return True

    def _sync_persisted_sketch(self) -> None:
        if not self._sketch_committed or not self._active_sketch_id:
            return
        obj = self.scene.find(self._active_sketch_id)
        if obj is None:
            return
        if not self._sketch_profiles:
            self.scene.remove({obj.id})
            self._active_sketch_id = None
            self._sketch_committed = False
            self.scene.dirty = True
            return
        rebuilt = make_sketch_object(self._sketch_profiles, obj.name)
        obj.mesh = rebuilt.mesh
        obj.position = rebuilt.position
        obj.rotation = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        self.scene.dirty = True

    def _sketch_objects(self) -> list[Object3D]:
        return [o for o in self.scene.objects if o.mesh.kind == "sketch"]

    def set_sketches_visible(self, visible: bool) -> None:
        for obj in self._sketch_objects():
            obj.visible = bool(visible)
        for sketch in self.scene.sketches:
            sketch["visible"] = bool(visible)
        self.scene.dirty = True
        self.renderer.options.show_empty_state = not any(o.visible for o in self.scene.objects) and not self.has_visible_sketches()
        self.structure_changed.emit()
        self.update()

    def has_visible_sketches(self) -> bool:
        if any(o.visible for o in self._sketch_objects()):
            return True
        return any(bool(s.get("visible", True)) for s in self.scene.sketches)

    def clear_sketches(self) -> None:
        ids = {o.id for o in self._sketch_objects()}
        if not ids and not self.scene.sketches:
            return
        if self.history:
            self.history.begin()
        if ids:
            self.scene.remove(ids)
        self.scene.sketches.clear()
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self._active_sketch_id = None
        if self._sketch_mode:
            self._sketch_committed = False
        self.renderer.options.show_empty_state = not any(o.visible for o in self.scene.objects) and not self.has_visible_sketches()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.update()

    def exit_sketch_mode(self) -> None:
        if not self._sketch_mode:
            return
        persisted = self._persist_sketch()
        self._sketch_mode = False
        self._sketch_start = None
        self._sketch_points = []
        self._sketch_cursor = None
        self._sketch_profiles = []
        self._sketch_cache = None
        self._sketch_cache_key = None
        self._sketch_dragging = False
        self._sketch_drag_moved = False
        self._close_loft_panel()
        self._active_sketch_id = None
        self.renderer.options.show_empty_state = True
        if persisted:
            self.structure_changed.emit()
        self.sketch_bar.hide()
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.hint.set_text(self._default_hint())
        self.hint.setVisible(not self.scene.selected)
        self.sketch_mode_changed.emit(False)
        self.update()

    def _set_sketch_tool(self, tool: str) -> None:
        if tool not in ("rectangle", "circle", "polyline", "polygon"):
            return
        self._sketch_tool = tool
        self._sketch_start = None
        self._sketch_points = []
        self._sketch_dragging = False
        self._sketch_drag_moved = False
        self.sketch_bar.set_tool(tool)
        self._update_sketch_hint()
        self.update()

    def _update_sketch_hint(self) -> None:
        hints = {
            "rectangle": "草图 · 矩形：依次点击两个角点",
            "circle": "草图 · 圆形：点击圆心，再点击半径",
            "polyline": "草图 · 折线：依次点击，双击或 Enter 完成",
            "polygon": "草图 · 正六边形：点击中心，再点击半径",
        }
        self.hint.set_text(hints.get(self._sketch_tool, "草图模式"))
        self.hint.setVisible(True)

    def _sketch_ground_point(self, pos: QPointF) -> tuple[float, float] | None:
        ground = self.camera.ground_hit(pos.x(), pos.y(), self.width(), self.height())
        if ground is None:
            return None
        x, z = ground[0], ground[2]
        if self._snap_enabled:
            x = round(x / self._snap_step) * self._snap_step
            z = round(z / self._snap_step) * self._snap_step
        return (x, z)

    def _sketch_click(self, pos: QPointF) -> None:
        point = self._sketch_ground_point(pos)
        if point is None:
            return
        self._sketch_cursor = point
        if self._sketch_tool == "polyline":
            if not self._sketch_points:
                self._sketch_points = [point]
            else:
                last = self._sketch_points[-1]
                if len(self._sketch_points) >= 3 and math.hypot(point[0] - self._sketch_points[0][0], point[1] - self._sketch_points[0][1]) <= max(2.0, self._snap_step * 2.5):
                    self._finish_polyline()
                    return
                if math.hypot(point[0] - last[0], point[1] - last[1]) > 0.35:
                    self._sketch_points.append(point)
            self.update()
            return

        if self._sketch_start is None:
            self._sketch_start = point
            self.update()
            return
        profile = self._profile_from_cursor(self._sketch_start, point)
        if profile is not None and profile.area > 0.5:
            self._sketch_profiles.append(profile)
            self.sketch_bar.set_profiles_ready(True)
            self._sync_persisted_sketch()
        self._sketch_start = None
        self._sketch_cursor = point
        self.update()

    def _profile_from_cursor(self, start: tuple[float, float], current: tuple[float, float]) -> SketchProfile | None:
        dx = current[0] - start[0]
        dz = current[1] - start[1]
        if self._sketch_tool == "rectangle":
            if abs(dx) < 0.4 or abs(dz) < 0.4:
                return None
            return rectangle_profile(start[0], start[1], current[0], current[1])
        radius = math.hypot(dx, dz)
        if radius < 0.4:
            return None
        if self._sketch_tool == "circle":
            return circle_profile(start[0], start[1], radius)
        if self._sketch_tool == "polygon":
            return polygon_profile(start[0], start[1], radius, 6)
        return None

    def _finish_polyline(self) -> None:
        if len(self._sketch_points) >= 3:
            pts = list(self._sketch_points)
            if math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]) > 0.4:
                # Auto-close so a single polyline can become a solid.
                pts.append(pts[0])
            pts = pts[:-1]
            profile = SketchProfile(ensure_ccw(pts), "polyline", label="折线轮廓")
            if profile.area > 0.5:
                self._sketch_profiles.append(profile)
                self.sketch_bar.set_profiles_ready(True)
                self._sync_persisted_sketch()
        self._sketch_points = []
        self.update()

    def _revolve_sketch(self, axis: str) -> None:
        if not self._sketch_profiles:
            self.toast_requested.emit("请先绘制一个闭合轮廓", "info")
            return
        self._persist_sketch()
        if self.history:
            self.history.begin()
        palette = [DEFAULT_OBJECT_COLOR]
        created: list[Object3D] = []
        for i, profile in enumerate(self._sketch_profiles):
            try:
                mesh, center = revolve_profile(profile, axis)
            except Exception as exc:
                self.toast_requested.emit(f"旋转成型失败：{exc}", "info")
                continue
            obj = Object3D(
                name=self.scene.next_name("旋转体"),
                mesh=mesh,
                position=center,
                color=palette[(len(self.scene.objects) + i) % len(palette)],
            )
            self.scene.add(obj, select=False)
            created.append(obj)
        if not created:
            if self.history:
                self.history.cancel()
            return
        self.scene.selected_ids = {o.id for o in created}
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self.exit_sketch_mode()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"已生成 {len(created)} 个旋转实体", "success")

    def open_loft_panel(self) -> None:
        if not self._sketch_mode or len(self._sketch_profiles) < 2:
            self.toast_requested.emit("放样需要草图中至少两个闭合轮廓", "info")
            return
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self._close_loft_panel()
        self.cancel_fillet()
        panel = LoftPanel(len(self._sketch_profiles), self)
        panel.apply_requested.connect(self._apply_loft)
        panel.cancel_requested.connect(self._close_loft_panel)
        self._loft_panel = panel
        self._layout_loft_panel()
        self._layout_sketch_extrude_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_loft_panel(self) -> None:
        if self._loft_panel is None:
            return
        panel = self._loft_panel
        self._loft_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_loft_panel(self) -> None:
        if self._loft_panel is None:
            return
        panel = self._loft_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def _apply_loft(self, height: float) -> None:
        if len(self._sketch_profiles) < 2:
            self.toast_requested.emit("放样需要至少两个闭合轮廓", "info")
            return
        self._persist_sketch()
        if self.history:
            self.history.begin()
        try:
            mesh, center = loft_profiles(self._sketch_profiles[-2], self._sketch_profiles[-1], height)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit(f"放样失败：{exc}", "info")
            return
        palette = [DEFAULT_OBJECT_COLOR]
        obj = Object3D(
            name=self.scene.next_name("放样结果"),
            mesh=mesh,
            position=center,
            color=palette[len(self.scene.objects) % len(palette)],
        )
        self.scene.add(obj, select=True)
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_loft_panel()
        self.exit_sketch_mode()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"放样完成 · 高度 {height:.1f} mm", "success")

    def _extrude_sketch(self) -> None:
        if not self._sketch_profiles:
            self.toast_requested.emit("请先绘制一个闭合轮廓", "info")
            return
        self._persist_sketch()
        height = self.sketch_bar.height_mm()
        if self.history:
            self.history.begin()
        palette = [DEFAULT_OBJECT_COLOR]
        created: list[Object3D] = []
        for i, profile in enumerate(self._sketch_profiles):
            try:
                mesh, center = extrude_profile(profile, height)
            except Exception:
                continue
            obj = Object3D(
                name=self.scene.next_name(f"拉伸{profile.label}"),
                mesh=mesh,
                position=center,
                color=palette[(len(self.scene.objects) + i) % len(palette)],
            )
            self.scene.add(obj, select=False)
            created.append(obj)
        if not created:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit("拉伸失败：轮廓可能自相交", "info")
            return
        self.scene.selected_ids = {o.id for o in created}
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.exit_sketch_mode()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"已从草图创建 {len(created)} 个实体", "success")

    def _paint_sketch(self, painter: QPainter) -> None:
        stored_objects = [
            obj for obj in self._sketch_objects()
            if obj.visible and obj.id != self._active_sketch_id
        ]
        legacy_sketches = [
            sketch for sketch in self.scene.sketches
            if bool(sketch.get("visible", True))
        ]
        if not self._sketch_mode and not stored_objects and not legacy_sketches:
            return
        width, height = self.width(), self.height()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        def world_point(point):
            return self.camera.project((point[0], 0.02, point[1]), width, height)

        def project3(point):
            return self.camera.project(point, width, height)

        # Retained sketch geometry stays visible after extrusion/revolve/loft.
        stored_line = QColor(theme.ACCENT_STRONG)
        stored_line.setAlpha(230)
        stored_fill = QColor(theme.ACCENT)
        stored_fill.setAlpha(18)
        for obj in stored_objects:
            for contour in sketch_world_contours(obj):
                if len(contour) < 3:
                    continue
                pts = [project3(p) for p in contour]
                painter.setPen(QPen(stored_line, 1.4, Qt.PenStyle.DashLine))
                painter.setBrush(stored_fill)
                painter.drawPolygon(QPolygonF(pts))
        for sketch in legacy_sketches:
            for raw in sketch.get("profiles", []):
                points = raw.get("points", [])
                if len(points) < 3:
                    continue
                pts = [world_point(p) for p in points]
                painter.setPen(QPen(stored_line, 1.4, Qt.PenStyle.DashLine))
                painter.setBrush(stored_fill)
                painter.drawPolygon(QPolygonF(pts))

        if not self._sketch_mode:
            painter.restore()
            return

        fill = QColor(theme.ACCENT)
        fill.setAlpha(28)
        line = QColor(theme.ACCENT_STRONG)
        for profile in self._sketch_profiles:
            pts = [world_point(p) for p in profile.points]
            if len(pts) < 3:
                continue
            poly = QPolygonF(pts)
            painter.setPen(QPen(line, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(fill)
            painter.drawPolygon(poly)
            if len(pts) <= 12:
                painter.setBrush(QColor(255, 255, 255, 245))
                for p in pts:
                    painter.drawEllipse(p, 2.3, 2.3)

        # In-progress preview.
        preview = None
        if self._sketch_tool == "polyline":
            pts = list(self._sketch_points)
            if self._sketch_cursor and (not pts or self._sketch_cursor != pts[-1]):
                pts.append(self._sketch_cursor)
            if len(pts) >= 2:
                painter.setPen(QPen(QColor(theme.ACCENT), 1.5, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                screen = [world_point(p) for p in pts]
                for a, b in zip(screen, screen[1:]):
                    painter.drawLine(a, b)
                for p in screen:
                    painter.setBrush(QColor(255, 255, 255, 245))
                    painter.setPen(QPen(QColor(theme.ACCENT), 1))
                    painter.drawEllipse(p, 2.5, 2.5)
        elif self._sketch_start is not None and self._sketch_cursor is not None:
            preview = self._profile_from_cursor(self._sketch_start, self._sketch_cursor)
            if preview:
                pts = [world_point(p) for p in preview.points]
                painter.setPen(QPen(QColor(theme.ACCENT), 1.5, Qt.PenStyle.DashLine))
                painter.setBrush(fill)
                painter.drawPolygon(QPolygonF(pts))

        # Dimension label near the cursor.
        if self._sketch_cursor is not None:
            cx, cz = self._sketch_cursor
            if preview is not None:
                x0, z0, x1, z1 = preview.bounds
                if self._sketch_tool == "rectangle":
                    text = f"{x1 - x0:.1f} × {z1 - z0:.1f} mm"
                elif self._sketch_tool == "circle":
                    text = f"R {math.hypot(x1 - x0, z1 - z0) / 2:.1f} mm"
                else:
                    text = f"{preview.label} · R {max(x1 - x0, z1 - z0) / 2:.1f} mm"
            elif self._sketch_tool == "polyline" and self._sketch_points:
                total = 0.0
                pts = self._sketch_points + [self._sketch_cursor]
                for a, b in zip(pts, pts[1:]):
                    total += math.hypot(b[0] - a[0], b[1] - a[1])
                text = f"长度 {total:.1f} mm"
            else:
                text = f"X {cx:.1f}  Z {cz:.1f} mm"
            pt = world_point((cx, cz))
            fm = QFontMetricsF(theme.font(9.5, QFont.Weight.Medium))
            tw = fm.horizontalAdvance(text) + 14
            box = QRectF(pt.x() + 12, pt.y() - 30, tw, 22)
            if box.right() > width - 8:
                box.moveRight(pt.x() - 12)
            if box.left() < 8:
                box.moveLeft(pt.x() + 12)
            painter.setPen(QPen(QColor(theme.BORDER), 1))
            painter.setBrush(QColor(255, 255, 255, 235))
            painter.drawRoundedRect(box, 3, 3)
            painter.setPen(QColor(theme.TEXT_SOFT))
            painter.setFont(theme.font(9.5, QFont.Weight.Medium))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

            marker = world_point((cx, cz))
            painter.setPen(QPen(QColor(theme.ACCENT_STRONG), 1.2))
            painter.drawLine(QPointF(marker.x() - 5, marker.y()), QPointF(marker.x() + 5, marker.y()))
            painter.drawLine(QPointF(marker.x(), marker.y() - 5), QPointF(marker.x(), marker.y() + 5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(marker, 7, 7)
        painter.restore()

    def _paint_gizmo(self, painter: QPainter) -> None:
        items = self._gizmo_geometry()
        if not items:
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        colors = ["#C76E73", "#6F9E79", "#6C83B8"]
        labels = ["X", "Y", "Z"]
        for item in items:
            color = QColor(colors[item["index"]])
            a, b = item["origin"], item["end"]
            if item["screen_len"] < 2.0:
                continue
            painter.setPen(QPen(color, 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(a, b)
            ux, uy = item["unit"].x(), item["unit"].y()
            px, py = -uy, ux
            if self._transform_tool == "scale":
                painter.setBrush(color)
                painter.setPen(QPen(QColor(255, 255, 255, 230), 1.1))
                painter.drawRect(QRectF(b.x() - 5, b.y() - 5, 10, 10))
            else:
                tip = QPointF(b.x() + ux * 1.5, b.y() + uy * 1.5)
                p1 = QPointF(b.x() - ux * 9 + px * 4.5, b.y() - uy * 9 + py * 4.5)
                p2 = QPointF(b.x() - ux * 9 - px * 4.5, b.y() - uy * 9 - py * 4.5)
                painter.setBrush(color)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawPolygon(QPolygonF([tip, p1, p2]))
            label_pos = QPointF(b.x() + ux * 16, b.y() + uy * 16)
            painter.setFont(theme.font(8.8, QFont.Weight.Bold))
            painter.setPen(color)
            painter.drawText(QRectF(label_pos.x() - 10, label_pos.y() - 10, 20, 20),
                             Qt.AlignmentFlag.AlignCenter, labels[item["index"]])
        painter.setBrush(QColor(255, 255, 255, 245))
        painter.setPen(QPen(QColor(theme.TEXT_SOFT), 1.1))
        painter.drawEllipse(items[0]["origin"], 3.8, 3.8)
        painter.restore()

    def _paint_sketch_pull(self, painter: QPainter) -> None:
        geom = self._sketch_pull_geometry()
        if geom is None and self._sketch_pull_drag is None:
            return
        if geom is not None:
            obj, origin, end = geom
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            color = QColor("#6F9E79")
            painter.setPen(QPen(color, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(origin, end)
            tip = QPointF(end.x(), end.y() - 2)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF([tip, QPointF(end.x() - 5, end.y() + 9), QPointF(end.x() + 5, end.y() + 9)]))
            painter.setFont(theme.font(8.8, QFont.Weight.Bold))
            painter.setPen(color)
            painter.drawText(QRectF(end.x() - 40, end.y() - 27, 80, 20), Qt.AlignmentFlag.AlignCenter, "拉伸草图")
            painter.restore()
        drag = self._sketch_pull_drag
        if drag is not None and self._sketch_pull_height > 0.1:
            sketch = drag["sketch"]
            contours = sketch_world_contours(sketch)
            base_y = sketch.position[1]
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            preview_pen = QPen(QColor(theme.ACCENT), 1.4, Qt.PenStyle.DashLine)
            painter.setPen(preview_pen)
            fill = QColor(theme.ACCENT); fill.setAlpha(22)
            painter.setBrush(fill)
            for contour in contours:
                top = [(p[0], p[1] + self._sketch_pull_height, p[2]) for p in contour]
                pts = [self.camera.project(p, self.width(), self.height()) for p in top]
                if len(pts) >= 3:
                    painter.drawPolygon(QPolygonF(pts))
                for i in range(0, len(contour), max(1, len(contour) // 6)):
                    a = self.camera.project(contour[i], self.width(), self.height())
                    b = self.camera.project(top[i], self.width(), self.height())
                    painter.drawLine(a, b)
            label = f"{self._sketch_pull_height:.1f} mm"
            if geom is not None:
                pos = geom[1]
                box = QRectF(pos.x() - 45, pos.y() - 150, 90, 22)
                painter.setPen(QPen(QColor(theme.BORDER), 1))
                painter.setBrush(QColor(255, 255, 255, 238))
                painter.drawRoundedRect(box, 4, 4)
                painter.setPen(QColor(theme.ACCENT_STRONG))
                painter.setFont(theme.font(9.5, QFont.Weight.Medium))
                painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
            painter.restore()

    # ------------------------------------------------------------------
    # Camera
    # ------------------------------------------------------------------
    def fit_view(self, animate: bool = True) -> None:
        bounds = self.scene.bounds()
        old = (self.camera.yaw, self.camera.pitch, self.camera.distance, self.camera.target)
        if bounds is None:
            target, distance = (0.0, 55.0, 0.0), 360.0
        else:
            lo, hi = bounds
            center = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
            radius = max(20.0, 0.5 * math.sqrt(sum((hi[i] - lo[i]) ** 2 for i in range(3))))
            fov = math.radians(self.camera.fov)
            distance = clamp(radius * 2.95, 70.0, 2200.0)
            target = center
        if animate and self.isVisible():
            self.animate_camera(self.camera.yaw, self.camera.pitch, distance, target)
        else:
            self.camera.distance = distance
            self.camera.target = target
        self.view_cube.refresh()
        self.update()

    def set_standard_view(self, label: str) -> None:
        angles = {
            "FRONT": (0.0, 0.0),
            "BACK": (180.0, 0.0),
            "RIGHT": (90.0, 0.0),
            "LEFT": (-90.0, 0.0),
            "TOP": (0.0, 86.0),
            "BOTTOM": (0.0, -72.0),
        }
        if label not in angles:
            return
        yaw, pitch = angles[label]
        # Use the closest equivalent angle for a continuous animation.
        delta = (yaw - self.camera.yaw + 180.0) % 360.0 - 180.0
        target_yaw = self.camera.yaw + delta
        fov = math.radians(self.camera.fov)
        bounds = self.scene.bounds()
        distance = self.camera.distance
        if bounds:
            lo, hi = bounds
            radius = max(20.0, 0.5 * math.sqrt(sum((hi[i] - lo[i]) ** 2 for i in range(3))))
            distance = clamp(radius * 2.55, 60.0, 2200.0)
        self.animate_camera(target_yaw, pitch, distance, self.camera.target)

    def toggle_projection(self) -> None:
        self.camera.ortho = not self.camera.ortho
        self.view_cube.refresh()
        self.update()
        self.toast_requested.emit(
            "已切换为正交视图" if self.camera.ortho else "已切换为透视视图",
            "info",
        )

    def animate_camera(self, yaw: float, pitch: float, distance: float, target: Vec3) -> None:
        self._begin_interaction()
        self._anim_from = (self.camera.yaw, self.camera.pitch, self.camera.distance, self.camera.target)
        self._anim_to = (yaw, pitch, distance, target)
        self._anim_start = time.monotonic()
        self._anim_timer.start()

    def _animate_step(self) -> None:
        t = clamp((time.monotonic() - self._anim_start) / self._anim_duration, 0.0, 1.0)
        ease = 1 - (1 - t) ** 3
        fy, fp, fd, ft = self._anim_from
        ty, tp, td, tt = self._anim_to
        self.camera.yaw = fy + (ty - fy) * ease
        self.camera.pitch = fp + (tp - fp) * ease
        self.camera.distance = fd + (td - fd) * ease
        self.camera.target = tuple(ft[i] + (tt[i] - ft[i]) * ease for i in range(3))  # type: ignore[assignment]
        if t >= 1.0:
            self._anim_timer.stop()
            self.camera.yaw = ty
            self.camera.pitch = tp
            self.camera.distance = td
            self.camera.target = tt
            self.view_cube.refresh()
            self._finish_interaction()
            return
        self._begin_interaction()
        self.view_cube.refresh()
        self._schedule_repaint()

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------
    def cycle_display_mode(self) -> None:
        modes = ["outlined", "shaded", "wireframe"]
        current = self.renderer.options.display_mode
        self.renderer.options.display_mode = modes[(modes.index(current) + 1) % len(modes)]
        self.view_toolbar.set_display_mode(self.renderer.options.display_mode)
        self.update()

    def _set_shadows(self, checked: bool) -> None:
        self.renderer.options.show_shadows = checked
        self.update()

    def _set_grid(self, checked: bool) -> None:
        self.renderer.options.show_grid = checked
        self.update()

    def _set_snap(self, checked: bool) -> None:
        self._snap_enabled = checked
        if self.view_toolbar.snap_btn.isChecked() != checked:
            self.view_toolbar.snap_btn.setChecked(checked)
        self._update_snap_chip()
        if not checked:
            self.toast_requested.emit("已关闭网格吸附", "info")
        self.update()

    def _update_snap_chip(self) -> None:
        factor = UNIT_FACTORS.get(self._units, 1.0)
        value = self._snap_step / factor
        if self._snap_enabled:
            self.snap_chip.set_value(f"{_fmt_number(value)} {self._units}")
        else:
            self.snap_chip.set_value("关闭")

    def _show_snap_menu(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { padding: 5px; border-radius: 4px; }")
        for step in (0.5, 1.0, 5.0, 10.0):
            action = menu.addAction(f"{_fmt_number(step)} mm")
            action.setCheckable(True)
            action.setChecked(abs(self._snap_step - step) < 1e-6)
            action.triggered.connect(lambda _checked=False, s=step: self._set_snap_step(s))
        menu.addSeparator()
        action = menu.addAction("关闭吸附")
        action.setCheckable(True)
        action.setChecked(not self._snap_enabled)
        action.triggered.connect(lambda: self._set_snap(False))
        menu.exec(self.snap_chip.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 4)))

    def _set_snap_step(self, step: float) -> None:
        self._snap_step = step
        self._snap_enabled = True
        self.view_toolbar.snap_btn.setChecked(True)
        self._update_snap_chip()
        self.update()

    def _show_units_menu(self) -> None:
        menu = QMenu(self)
        for unit in ("mm", "cm", "in"):
            action = menu.addAction({"mm": "毫米 (mm)", "cm": "厘米 (cm)", "in": "英寸 (in)"}[unit])
            action.setCheckable(True)
            action.setChecked(self._units == unit)
            action.triggered.connect(lambda _checked=False, u=unit: self.set_units(u))
        menu.exec(self.units_chip.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 4)))

    def set_units(self, unit: str) -> None:
        if unit not in UNIT_FACTORS:
            return
        if self._fillet_panel is not None:
            self.cancel_fillet()
        self._units = unit
        self.units_chip.set_value(unit)
        self._update_snap_chip()
        self.renderer.set_units(unit)
        self.units_changed.emit(unit)
        self.update()

    @property
    def units(self) -> str:
        return self._units

    @property
    def snap_step(self) -> float:
        return self._snap_step

    @property
    def snap_enabled(self) -> bool:
        return self._snap_enabled

    # ------------------------------------------------------------------
    # Selection
    # ------------------------------------------------------------------
    def pick_object(self, x: float, y: float) -> Object3D | None:
        origin, direction = self.camera.ray(x, y, self.width(), self.height())
        best: tuple[float, Object3D] | None = None
        for obj in self.scene.visible_objects():
            lo, hi = obj.world_bounds()
            pad = 0.6
            if not _ray_box(origin, direction, (lo[0] - pad, lo[1] - pad, lo[2] - pad), (hi[0] + pad, hi[1] + pad, hi[2] + pad)):
                continue
            verts = obj.world_vertices()
            for face in obj.mesh.faces:
                if len(face) < 3:
                    continue
                a = verts[face[0]]
                for k in range(1, len(face) - 1):
                    t = _ray_triangle(origin, direction, a, verts[face[k]], verts[face[k + 1]])
                    if t is not None and (best is None or t < best[0]):
                        best = (t, obj)
        return best[1] if best else None

    def pick_sketch(self, x: float, y: float) -> Object3D | None:
        best: tuple[float, Object3D] | None = None
        for obj in reversed(self.scene.visible_objects()):
            if obj.mesh.kind != "sketch":
                continue
            for contour in sketch_world_contours(obj):
                projected = [self.camera.project(p, self.width(), self.height()) for p in contour]
                for i in range(len(projected)):
                    a = projected[i]
                    b = projected[(i + 1) % len(projected)]
                    dx, dy = b.x() - a.x(), b.y() - a.y()
                    length2 = dx * dx + dy * dy
                    if length2 < 1e-9:
                        dist = math.hypot(x - a.x(), y - a.y())
                    else:
                        t = max(0.0, min(1.0, ((x - a.x()) * dx + (y - a.y()) * dy) / length2))
                        dist = math.hypot(x - (a.x() + t * dx), y - (a.y() + t * dy))
                    if dist < 7.0 and (best is None or dist < best[0]):
                        best = (dist, obj)
        return best[1] if best else None

    def select_all(self) -> None:
        self.scene.select_all()
        self._notify_selection()

    def select_object_by_id(self, obj_id: str, additive: bool = False) -> None:
        if self._sketch_mode:
            self.exit_sketch_mode()
        obj = self.scene.find(obj_id)
        if not obj:
            return
        self.scene.select(obj, additive=additive)
        self._notify_selection()

    def toggle_grid(self) -> None:
        checked = not self.view_toolbar.grid_btn.isChecked()
        self.view_toolbar.grid_btn.setChecked(checked)
        self._set_grid(checked)

    def toggle_shadows(self) -> None:
        checked = not self.view_toolbar.shadows_btn.isChecked()
        self.view_toolbar.shadows_btn.setChecked(checked)
        self._set_shadows(checked)

    def clear_selection(self) -> None:
        self.scene.selected_ids.clear()
        self._notify_selection()

    def _notify_object_changed(self) -> None:
        self.object_changed.emit()
        self.update()
        self.context.set_selection(self.scene.selected)

    # ------------------------------------------------------------------
    # Fillet
    # ------------------------------------------------------------------
    def open_fillet_panel(self) -> None:
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        selected = self.scene.selected
        if not selected:
            self.toast_requested.emit("请选择一个实体来倒圆角", "info")
            return
        if len(selected) > 1:
            self.toast_requested.emit("圆角一次只能处理一个实体", "info")
            return
        obj = selected[0]
        info = inspect_mesh(obj.mesh)
        if not info.supported:
            self.toast_requested.emit(info.message or "该实体暂不支持圆角", "info")
            return

        self.cancel_fillet()
        self._fillet_session = _FilletSession(obj, obj.mesh, info)
        default_radius = info.current_radius
        if default_radius <= 0.0:
            default_radius = clamp(info.max_radius * 0.45, 0.1, info.max_radius)
        self._pending_fillet_radius = default_radius

        panel = FilletPanel(
            obj.name,
            info.max_radius,
            default_radius,
            self._units,
            self,
        )
        panel.radius_changed.connect(self._on_fillet_radius_changed)
        panel.apply_requested.connect(self.apply_fillet)
        panel.cancel_requested.connect(self.cancel_fillet)
        self._fillet_panel = panel
        self._layout_fillet_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()
        if info.current_radius <= 0.0:
            # Start with a live preview so the panel has an immediate effect.
            self._fillet_timer.start(30)

    def _layout_fillet_panel(self) -> None:
        if self._fillet_panel is None:
            return
        panel = self._fillet_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - 56 - panel.height() - 14
        panel.move(max(10, x), max(14, y))

    def _on_fillet_radius_changed(self, radius_mm: float) -> None:
        if self._fillet_session is None:
            return
        self._pending_fillet_radius = radius_mm
        self._fillet_timer.start()

    def _update_fillet_preview(self) -> None:
        if self._fillet_session is None:
            return
        session = self._fillet_session
        mesh = build_rounded_mesh(session.info, self._pending_fillet_radius)
        session.obj.mesh = mesh
        self._begin_interaction()
        self._schedule_repaint()

    def apply_fillet(self) -> None:
        if self._fillet_session is None or self._fillet_panel is None:
            return
        self._fillet_timer.stop()
        session = self._fillet_session
        radius = self._fillet_panel.radius_mm()
        panel = self._fillet_panel
        # Restore the original mesh first so the undo snapshot captures the
        # unrounded state, regardless of the live preview.
        session.obj.mesh = session.original_mesh
        if self.history:
            self.history.begin()
        final_mesh = build_rounded_mesh(session.info, radius)
        session.obj.mesh = final_mesh
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._finish_interaction()
        self._close_fillet_panel()
        self._fillet_session = None
        self._notify_object_changed()
        self.structure_changed.emit()
        unit_factor = {"mm": 1.0, "cm": 10.0, "in": 25.4}.get(self._units, 1.0)
        value = radius / unit_factor
        formatted = (f"{value:.2f}").rstrip("0").rstrip(".") if self._units != "mm" else (f"{value:.1f}".rstrip("0").rstrip("."))
        self.toast_requested.emit(f"已倒圆角 · 半径 {formatted} {self._units}", "success")

    def cancel_fillet(self) -> None:
        if self._fillet_session is not None:
            self._fillet_session.obj.mesh = self._fillet_session.original_mesh
            self._fillet_session = None
        self._fillet_timer.stop()
        if self._fillet_panel is not None:
            self._close_fillet_panel()
            self.update()

    def _close_fillet_panel(self) -> None:
        if self._fillet_panel is not None:
            panel = self._fillet_panel
            self._fillet_panel = None
            panel.hide()
            panel.deleteLater()

    def has_fillet_panel(self) -> bool:
        return self._fillet_panel is not None

    # ------------------------------------------------------------------
    # Retained sketch extrude
    # ------------------------------------------------------------------
    def extrude_selected_sketch(self) -> None:
        if self._sketch_mode:
            self._extrude_sketch()
            return
        selected = self.scene.selected
        if len(selected) == 1 and selected[0].mesh.kind == "sketch":
            self.open_sketch_extrude_panel()
            return
        self.toast_requested.emit("请选择一个保留草图，或按 K 新建草图", "info")

    def open_sketch_extrude_panel(self) -> None:
        selected = self.scene.selected
        if len(selected) != 1 or selected[0].mesh.kind != "sketch":
            self.toast_requested.emit("请先选择一个保留草图", "info")
            return
        self._close_sketch_extrude_panel()
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self.cancel_fillet()
        panel = SketchExtrudePanel(selected[0].name, self)
        panel.apply_requested.connect(self._apply_sketch_extrude)
        panel.cancel_requested.connect(self._close_sketch_extrude_panel)
        self._sketch_extrude_panel = panel
        self._layout_sketch_extrude_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_sketch_extrude_panel(self) -> None:
        if self._sketch_extrude_panel is None:
            return
        panel = self._sketch_extrude_panel
        self._sketch_extrude_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_sketch_extrude_panel(self) -> None:
        if self._sketch_extrude_panel is None:
            return
        panel = self._sketch_extrude_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def _apply_sketch_extrude(self, height: float) -> None:
        selected = self.scene.selected
        if len(selected) != 1 or selected[0].mesh.kind != "sketch":
            self._close_sketch_extrude_panel()
            self.toast_requested.emit("请先选择一个保留草图", "info")
            return
        sketch = selected[0]
        if abs(sketch.rotation[0]) > 1e-5 or abs(sketch.rotation[2]) > 1e-5:
            self.toast_requested.emit("请保持草图水平，暂不支持倾斜草图拉伸", "info")
            return
        profiles = sketch_world_profiles(sketch)
        if not profiles:
            self.toast_requested.emit("草图没有闭合轮廓", "info")
            return
        if self.history:
            self.history.begin()
        created: list[Object3D] = []
        palette = [DEFAULT_OBJECT_COLOR]
        base_y = sketch.position[1]
        for i, profile in enumerate(profiles):
            if profile.area <= 1e-5:
                continue
            try:
                mesh, center = extrude_profile(profile, height)
            except Exception:
                continue
            obj = Object3D(
                name=self.scene.next_name("草图拉伸"),
                mesh=mesh,
                position=(center[0], base_y + height / 2.0, center[2]),
                color=palette[(len(self.scene.objects) + i) % len(palette)],
            )
            self.scene.add(obj, select=False)
            created.append(obj)
        if not created:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit("草图拉伸失败，请检查轮廓", "info")
            return
        self.scene.selected_ids = {o.id for o in created}
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_sketch_extrude_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"已从草图创建 {len(created)} 个实体", "success")

    # ------------------------------------------------------------------
    # Press/Pull
    # ------------------------------------------------------------------
    def open_pull_panel(self) -> None:
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self.cancel_fillet()
        selected = self.scene.selected
        if len(selected) != 1:
            self.toast_requested.emit("请选择一个实体来推拉", "info")
            return
        obj = selected[0]
        info = pull_info(obj)
        if info is None:
            self.toast_requested.emit("推拉支持长方体、圆柱、圆锥、圆台和草图拉伸实体", "info")
            return
        panel = PullPanel(obj.name, info["world_height"], info["max_out"], info["max_in"], self)
        panel.apply_requested.connect(self.apply_pull)
        panel.cancel_requested.connect(self._close_pull_panel)
        self._pull_panel = panel
        self._layout_pull_panel()
        self._layout_loft_panel()
        self._layout_sketch_extrude_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_pull_panel(self) -> None:
        if self._pull_panel is None:
            return
        panel = self._pull_panel
        self._pull_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_pull_panel(self) -> None:
        if self._pull_panel is None:
            return
        panel = self._pull_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def apply_pull(self, distance: float) -> None:
        selected = self.scene.selected
        if len(selected) != 1:
            self._close_pull_panel()
            self.toast_requested.emit("请选择一个实体来推拉", "info")
            return
        obj = selected[0]
        info = pull_info(obj)
        if info is None:
            self._close_pull_panel()
            self.toast_requested.emit("推拉支持长方体、圆柱、圆锥、圆台和草图拉伸实体", "info")
            return
        if self.history:
            self.history.begin()
        try:
            mesh, position = pull_object(obj, distance)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit(f"推拉失败：{exc}", "info")
            return
        result = Object3D(
            name=obj.name,
            mesh=mesh,
            position=position,
            rotation=obj.rotation,
            scale=obj.scale,
            color=obj.color,
        )
        self.scene.remove({obj.id})
        self.scene.add(result, select=True)
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_pull_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"推拉完成 · {distance:+.1f} mm", "success")

    # ------------------------------------------------------------------
    # Split
    # ------------------------------------------------------------------
    def open_split_panel(self) -> None:
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self.cancel_fillet()
        selected = self.scene.selected
        if len(selected) != 1:
            self.toast_requested.emit("请选择一个实体来分割", "info")
            return
        obj = selected[0]
        if sum(len(o.mesh.faces) for o in selected) > 4000:
            self.toast_requested.emit("实体面数过多，分割可能过慢", "info")
            return
        lo, hi = obj.world_bounds()
        half_extent = max(0.6, max(hi[i] - lo[i] for i in range(3)) * 0.5)
        panel = SplitPanel(obj.name, half_extent, self)
        panel.apply_requested.connect(self.apply_split)
        panel.cancel_requested.connect(self._close_split_panel)
        self._split_panel = panel
        self._layout_split_panel()
        self._layout_pull_panel()
        self._layout_loft_panel()
        self._layout_sketch_extrude_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_split_panel(self) -> None:
        if self._split_panel is None:
            return
        panel = self._split_panel
        self._split_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_split_panel(self) -> None:
        if self._split_panel is None:
            return
        panel = self._split_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def apply_split(self, axis: int, offset: float) -> None:
        selected = self.scene.selected
        if len(selected) != 1:
            self._close_split_panel()
            self.toast_requested.emit("请选择一个实体来分割", "info")
            return
        obj = selected[0]
        if self.history:
            self.history.begin()
        try:
            first, second = split_object(obj, axis, offset)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit(f"分割失败：{exc}", "info")
            return
        parts: list[Object3D] = []
        for label, (mesh, center) in (("A", first), ("B", second)):
            part = Object3D(
                name=self.scene.next_name(f"分割 {label}"),
                mesh=mesh,
                position=center,
                color=obj.color,
            )
            self.scene.add(part, select=False)
            parts.append(part)
        self.scene.remove({obj.id})
        self.scene.selected_ids = {p.id for p in parts}
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_split_panel()
        self._close_pull_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit("已用坐标平面分割为两个实体", "success")

    # ------------------------------------------------------------------
    # Text
    # ------------------------------------------------------------------
    def open_text_panel(self) -> None:
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self.cancel_fillet()
        if self._sketch_mode:
            self.exit_sketch_mode()
        panel = TextPanel(self)
        panel.apply_requested.connect(self.apply_text)
        panel.cancel_requested.connect(self._close_text_panel)
        self._text_panel = panel
        self._layout_text_panel()
        self._layout_split_panel()
        self._layout_pull_panel()
        self._layout_loft_panel()
        self._layout_sketch_extrude_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_text_panel(self) -> None:
        if self._text_panel is None:
            return
        panel = self._text_panel
        self._text_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_text_panel(self) -> None:
        if self._text_panel is None:
            return
        panel = self._text_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def apply_text(self, options: dict) -> None:
        text = str(options.get("text", "")).strip()
        if not text:
            self.toast_requested.emit("请输入文字内容", "info")
            return
        if len(text) > 24:
            self.toast_requested.emit("文字最多 24 个字符", "info")
            return
        height = float(options.get("height", 20.0))
        thickness = float(options.get("thickness", 5.0))
        if self.history:
            self.history.begin()
        try:
            mesh, center = build_text_mesh(text, height, thickness)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit(f"文字创建失败：{exc}", "info")
            return
        ground = self.camera.ground_hit(self.width() / 2, self.height() / 2, self.width(), self.height())
        px, pz = (ground[0], ground[2]) if ground is not None else (0.0, 0.0)
        palette = [DEFAULT_OBJECT_COLOR]
        obj = Object3D(
            name=self.scene.next_name(f"文字 {text[:10]}"),
            mesh=mesh,
            position=(px, center[1], pz),
            color=palette[len(self.scene.objects) % len(palette)],
        )
        self.scene.add(obj, select=True)
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_text_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"已创建文字实体 · {text[:16]}", "success")

    # ------------------------------------------------------------------
    # Chamfer
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Holes and sweep
    # ------------------------------------------------------------------
    def open_hole_panel(self) -> None:
        for close in (
            self._close_pattern_panel,
            self._close_shell_panel,
            self._close_chamfer_panel,
            self._close_text_panel,
            self._close_split_panel,
            self._close_pull_panel,
            self._close_sweep_panel,
            self._close_hole_panel,
        ):
            close()
        self.cancel_fillet()
        selected = self.scene.selected
        if len(selected) != 1 or selected[0].mesh.kind == "sketch":
            self.toast_requested.emit("请选择一个实体来打孔", "info")
            return
        obj = selected[0]
        panel = HolePanel(obj.name, obj.mesh.size()[1], self)
        panel.apply_requested.connect(self._apply_hole)
        panel.cancel_requested.connect(self._close_hole_panel)
        self._hole_panel = panel
        self._layout_hole_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_hole_panel(self) -> None:
        if self._hole_panel is None:
            return
        panel = self._hole_panel
        self._hole_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_hole_panel(self) -> None:
        if self._hole_panel is None:
            return
        panel = self._hole_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def _apply_hole(self, options: dict) -> None:
        selected = self.scene.selected
        if len(selected) != 1:
            self._close_hole_panel()
            self.toast_requested.emit("请选择一个实体来打孔", "info")
            return
        obj = selected[0]
        args = {"target": obj.name, "holes": [dict(options)], "segments": 48}
        if self.history:
            self.history.begin()
        try:
            apply_feature(self.scene, ParameterSet(self.scene.params), "drill_holes", args)
            record(self.scene, "drill_holes", args)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self._close_hole_panel()
            self.toast_requested.emit(f"打孔失败：{exc}", "info")
            return
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_hole_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        diameter = options.get("diameter", 0)
        self.toast_requested.emit(f"打孔完成 · ⌀{diameter:.1f} mm", "success")

    def open_sweep_panel(self) -> None:
        for close in (
            self._close_pattern_panel,
            self._close_shell_panel,
            self._close_chamfer_panel,
            self._close_text_panel,
            self._close_split_panel,
            self._close_pull_panel,
            self._close_sweep_panel,
            self._close_hole_panel,
        ):
            close()
        self.cancel_fillet()
        profile: SketchProfile | None = None
        label = "未选中草图 · 使用 20×20 正方形"
        for obj in self.scene.selected:
            profiles = profiles_from_sketch_object(obj)
            if profiles:
                profile = profiles[0]
                label = f"{obj.name} · {profile.label}（{len(profile.points)} 点）"
                break
        if profile is None:
            profile = SketchProfile([(-10.0, -10.0), (10.0, -10.0), (10.0, 10.0), (-10.0, 10.0)])
        self._sweep_profile = profile
        panel = SweepPanel(label, self)
        panel.apply_requested.connect(self._apply_sweep)
        panel.cancel_requested.connect(self._close_sweep_panel)
        self._sweep_panel = panel
        self._layout_sweep_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_sweep_panel(self) -> None:
        if self._sweep_panel is None:
            return
        panel = self._sweep_panel
        self._sweep_panel = None
        self._sweep_profile = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_sweep_panel(self) -> None:
        if self._sweep_panel is None:
            return
        panel = self._sweep_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def _apply_sweep(self, options: dict) -> None:
        profile = self._sweep_profile
        if profile is None:
            self._close_sweep_panel()
            return
        args = {
            "points": [[float(x), float(z)] for x, z in profile.points],
            "path": [[float(v) for v in point] for point in options.get("path", [])],
            "steps": int(options.get("steps", 48)),
            "closed_path": bool(options.get("closed_path", False)),
        }
        if self.history:
            self.history.begin()
        try:
            apply_feature(self.scene, ParameterSet(self.scene.params), "sweep", args)
            record(self.scene, "sweep", args)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self._close_sweep_panel()
            self.toast_requested.emit(f"扫掠失败：{exc}", "info")
            return
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_sweep_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit("扫掠完成", "success")

    def open_chamfer_panel(self) -> None:
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self.cancel_fillet()
        selected = self.scene.selected
        if len(selected) != 1:
            self.toast_requested.emit("请选择一个实体来倒角", "info")
            return
        obj = selected[0]
        info = inspect_chamfer(obj.mesh)
        if not info.supported:
            self.toast_requested.emit(info.message or "当前实体不支持倒角", "info")
            return
        default = min(2.0, info.max_size * 0.22)
        panel = ChamferPanel(obj.name, default, info.max_size, self)
        panel.apply_requested.connect(self.apply_chamfer)
        panel.cancel_requested.connect(self._close_chamfer_panel)
        self._chamfer_panel = panel
        self._layout_chamfer_panel()
        self._layout_text_panel()
        self._layout_split_panel()
        self._layout_pull_panel()
        self._layout_loft_panel()
        self._layout_sketch_extrude_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_chamfer_panel(self) -> None:
        if self._chamfer_panel is None:
            return
        panel = self._chamfer_panel
        self._chamfer_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_chamfer_panel(self) -> None:
        if self._chamfer_panel is None:
            return
        panel = self._chamfer_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def apply_chamfer(self, size: float) -> None:
        selected = self.scene.selected
        if len(selected) != 1:
            self._close_chamfer_panel()
            self.toast_requested.emit("请选择一个实体来倒角", "info")
            return
        obj = selected[0]
        info = inspect_chamfer(obj.mesh)
        if not info.supported:
            self._close_chamfer_panel()
            self.toast_requested.emit(info.message or "当前实体不支持倒角", "info")
            return
        if self.history:
            self.history.begin()
        try:
            mesh = build_chamfered_box(info.base_params, size)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit(f"倒角失败：{exc}", "info")
            return
        result = Object3D(
            name=self.scene.next_name("倒角结果"),
            mesh=mesh,
            position=obj.position,
            rotation=obj.rotation,
            scale=obj.scale,
            color=obj.color,
        )
        self.scene.remove({obj.id})
        self.scene.add(result, select=True)
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_chamfer_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"倒角完成 · 倒角距离 {size:.1f} mm", "success")

    # ------------------------------------------------------------------
    # Shell
    # ------------------------------------------------------------------
    def open_shell_panel(self) -> None:
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self.cancel_fillet()
        selected = self.scene.selected
        if len(selected) != 1:
            self.toast_requested.emit("请选择一个实体来抽壳", "info")
            return
        obj = selected[0]
        limits = shell_limits(obj)
        if limits is None:
            self.toast_requested.emit("当前抽壳支持长方体与圆柱", "info")
            return
        default, maximum = limits
        panel = ShellPanel(obj.name, default, maximum, self)
        panel.apply_requested.connect(self.apply_shell)
        panel.cancel_requested.connect(self._close_shell_panel)
        self._shell_panel = panel
        self._layout_shell_panel()
        self._layout_chamfer_panel()
        self._layout_text_panel()
        self._layout_split_panel()
        self._layout_pull_panel()
        self._layout_loft_panel()
        self._layout_sketch_extrude_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_shell_panel(self) -> None:
        if self._shell_panel is None:
            return
        panel = self._shell_panel
        self._shell_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_shell_panel(self) -> None:
        if self._shell_panel is None:
            return
        panel = self._shell_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def apply_shell(self, thickness: float) -> None:
        selected = self.scene.selected
        if len(selected) != 1:
            self._close_shell_panel()
            self.toast_requested.emit("请选择一个实体来抽壳", "info")
            return
        obj = selected[0]
        limits = shell_limits(obj)
        if limits is None:
            self._close_shell_panel()
            self.toast_requested.emit("当前抽壳支持长方体与圆柱", "info")
            return
        if self.history:
            self.history.begin()
        try:
            mesh, center = build_shell(obj, thickness)
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit(f"抽壳失败：{exc}", "info")
            return
        result = Object3D(
            name=self.scene.next_name("抽壳结果"),
            mesh=mesh,
            position=center,
            color=obj.color,
        )
        self.scene.remove({obj.id})
        self.scene.add(result, select=True)
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_shell_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"抽壳完成 · 壁厚 {thickness:.1f} mm", "success")

    # ------------------------------------------------------------------
    # Boolean
    # ------------------------------------------------------------------
    def boolean_selected(self, operation: str) -> None:
        selected = self.scene.selected
        if len(selected) != 2:
            self.toast_requested.emit("布尔运算需要恰好选择两个实体", "info")
            return
        total_faces = sum(len(o.mesh.faces) for o in selected)
        if total_faces > 4000:
            self.toast_requested.emit("两个实体面数过多，布尔运算可能过慢（上限 4000 面）", "info")
            return
        base, tool = selected
        names = {"union": "合并", "subtract": "相减", "intersect": "相交"}
        label = names.get(operation, "布尔")
        if self.history:
            self.history.begin()
        try:
            mesh, center = boolean_mesh(
                base.mesh,
                base.world_vertices(),
                tool.mesh,
                tool.world_vertices(),
                operation,
            )
        except Exception as exc:
            if self.history:
                self.history.cancel()
            self.toast_requested.emit(f"{label}失败：{exc}", "info")
            return
        result = Object3D(
            name=self.scene.next_name(f"{label}结果"),
            mesh=mesh,
            position=center,
            color=base.color,
        )
        self.scene.remove({base.id, tool.id})
        self.scene.add(result, select=True)
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"{label}完成 · 原实体已合并", "success")

    # ------------------------------------------------------------------
    # Pattern and alignment
    # ------------------------------------------------------------------
    def open_pattern_panel(self) -> None:
        self._close_pattern_panel()
        self._close_shell_panel()
        self._close_chamfer_panel()
        self._close_text_panel()
        self._close_split_panel()
        self._close_pull_panel()
        self.cancel_fillet()
        selected = self.scene.selected
        if not selected:
            self.toast_requested.emit("请先选择要阵列或镜像的对象", "info")
            return
        if self._sketch_mode:
            self.exit_sketch_mode()
        cx, cz = selection_center(selected)
        panel = PatternPanel(len(selected), cx, cz, self)
        panel.apply_requested.connect(self.apply_pattern)
        panel.cancel_requested.connect(self._close_pattern_panel)
        self._pattern_panel = panel
        self._layout_pattern_panel()
        panel.show()
        panel.raise_()
        panel.setFocus()
        self.hint.hide()

    def _close_pattern_panel(self) -> None:
        if self._pattern_panel is None:
            return
        panel = self._pattern_panel
        self._pattern_panel = None
        panel.hide()
        panel.deleteLater()
        self.hint.setVisible(not self.scene.selected and not self._sketch_mode)

    def _layout_pattern_panel(self) -> None:
        if self._pattern_panel is None:
            return
        panel = self._pattern_panel
        x = (self.width() - panel.width()) // 2
        y = self.height() - theme.px(56) - panel.height() - theme.px(12)
        panel.move(max(theme.px(10), x), max(theme.px(14), y))

    def apply_pattern(self, options: dict) -> None:
        selected = list(self.scene.selected)
        if not selected:
            self._close_pattern_panel()
            self.toast_requested.emit("请先选择对象", "info")
            return
        kind = options.get("kind", "rect")
        if kind == "rect":
            nx = int(options.get("count_x", 1))
            nz = int(options.get("count_z", 1))
            if (nx * nz - 1) * len(selected) > 500:
                self.toast_requested.emit("阵列实例过多，请减少数量（最多 500 个副本）", "info")
                return
            copies = rectangular_copies(
                selected, nx, nz, float(options.get("spacing_x", 0)), float(options.get("spacing_z", 0))
            )
            label = "矩形阵列"
        elif kind == "circular":
            count = int(options.get("count", 2))
            if (count - 1) * len(selected) > 500:
                self.toast_requested.emit("阵列实例过多，请减少数量（最多 500 个副本）", "info")
                return
            copies = circular_copies(
                selected,
                count,
                float(options.get("angle", 360)),
                (float(options.get("center_x", 0)), float(options.get("center_z", 0))),
            )
            label = "圆周阵列"
        else:
            copies = mirrored_copies(selected, str(options.get("axis", "x")))
            label = "镜像"
        if not copies:
            self.toast_requested.emit("当前参数不会生成新对象", "info")
            return
        if self.history:
            self.history.begin()
        for copy in copies:
            copy.name = self.scene.next_name(copy.name)
            self.scene.add(copy, select=False)
        self.scene.selected_ids = {o.id for o in selected} | {c.id for c in copies}
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._close_pattern_panel()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"已生成{label} · {len(copies)} 个副本", "success")

    def align_selected(self, spec: str) -> None:
        try:
            axis_text, mode = spec.split(":", 1)
            axis = int(axis_text)
        except Exception:
            return
        selected = self.scene.selected
        if len(selected) < 2:
            self.toast_requested.emit("对齐至少需要选择两个对象", "info")
            return
        positions = aligned_positions(selected, axis, mode)
        if not positions:
            return
        if self.history:
            self.history.begin()
        for obj in selected:
            pos = positions.get(obj.id)
            if pos is not None:
                obj.position = pos
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self._notify_object_changed()
        self._notify_selection()
        labels = {(0, "min"): "左对齐", (0, "center"): "水平居中", (0, "max"): "右对齐",
                  (1, "min"): "底部对齐", (1, "center"): "垂直居中", (1, "max"): "顶部对齐",
                  (2, "min"): "后对齐", (2, "center"): "深度居中", (2, "max"): "前对齐"}
        self.toast_requested.emit(labels.get((axis, mode), "已对齐"), "success")

    # ------------------------------------------------------------------
    # Object operations
    # ------------------------------------------------------------------
    def add_primitive(self, kind: str) -> None:
        self.cancel_fillet()
        palette = [DEFAULT_OBJECT_COLOR]
        color = palette[len(self.scene.objects) % len(palette)]
        if self.history:
            self.history.begin()
        obj = self.scene.add_primitive(kind, color=color)
        if self.history:
            self.history.commit()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.set_transform_tool("move")
        size = obj.mesh.size()
        self.toast_requested.emit(
            f"已添加{obj.name}（位于原点）  {_fmt_number(size[0])} × {_fmt_number(size[1])} × {_fmt_number(size[2])} mm",
            "success",
        )

    def duplicate_selected(self) -> None:
        self.cancel_fillet()
        if not self.scene.selected:
            self.toast_requested.emit("请选择要复制的对象", "info")
            return
        if self.history:
            self.history.begin()
        copies = self.scene.duplicate()
        if self.history:
            self.history.commit()
        if copies:
            self._notify_selection()
            self._notify_object_changed()
            self.structure_changed.emit()
            self.toast_requested.emit("已复制所选对象", "success")

    def delete_selected(self) -> None:
        self.cancel_fillet()
        if not self.scene.selected:
            return
        if self.history:
            self.history.begin()
        self.scene.remove(list(self.scene.selected_ids))
        if self.history:
            self.history.commit()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit("对象已删除", "info")

    def toggle_visibility(self, obj_id: str) -> None:
        self.cancel_fillet()
        obj = self.scene.find(obj_id)
        if not obj:
            return
        if self.history:
            self.history.begin()
        obj.visible = not obj.visible
        if not obj.visible:
            self.scene.selected_ids.discard(obj.id)
        if self.history:
            self.history.commit()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()

    def apply_material(self, color: str) -> None:
        self.cancel_fillet()
        if not self.scene.selected:
            self.toast_requested.emit("请先选择对象，再应用材质", "info")
            return
        if self.history:
            self.history.begin()
        for obj in self.scene.selected:
            obj.color = color
        if self.history:
            self.history.commit()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit("材质已应用", "success")

    def nudge_selected(self, dx: float = 0.0, dy: float = 0.0, dz: float = 0.0) -> None:
        self.cancel_fillet()
        if not self.scene.selected:
            return
        if self.history:
            self.history.begin()
        for obj in self.scene.selected:
            obj.position = (obj.position[0] + dx, obj.position[1] + dy, obj.position[2] + dz)
        if self.history:
            self.history.commit()
        self._notify_object_changed()

    def frame_selection(self) -> None:
        if not self.scene.selected:
            self.fit_view()
            return
        mins = [math.inf, math.inf, math.inf]
        maxs = [-math.inf, -math.inf, -math.inf]
        for obj in self.scene.selected:
            lo, hi = obj.world_bounds()
            for i in range(3):
                mins[i] = min(mins[i], lo[i])
                maxs[i] = max(maxs[i], hi[i])
        center = tuple((mins[i] + maxs[i]) / 2 for i in range(3))
        radius = max(18.0, 0.5 * math.sqrt(sum((maxs[i] - mins[i]) ** 2 for i in range(3))))
        self.animate_camera(self.camera.yaw, self.camera.pitch, clamp(radius * 3.2, 60, 1800), center)  # type: ignore[arg-type]

    # ------------------------------------------------------------------
    # Mouse interaction
    # ------------------------------------------------------------------
    def _snap(self, value: float) -> float:
        if not self._snap_enabled:
            return value
        return round(value / self._snap_step) * self._snap_step

    def _begin_edit(self) -> None:
        if not self._history_open:
            if self.history:
                self.history.begin()
            self._history_open = True

    def _commit_edit(self, moved: bool) -> None:
        if self._history_open:
            if moved and self.history:
                self.history.commit()
            elif self.history:
                self.history.cancel()
            self._history_open = False
        if moved:
            self._notify_object_changed()

    def _selection_center(self) -> Vec3 | None:
        selected = self.scene.selected
        if not selected:
            return None
        lo = [math.inf, math.inf, math.inf]
        hi = [-math.inf, -math.inf, -math.inf]
        for obj in selected:
            a, b = obj.world_bounds()
            for i in range(3):
                lo[i] = min(lo[i], a[i])
                hi[i] = max(hi[i], b[i])
        return ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)

    def _gizmo_geometry(self) -> list[dict] | None:
        if self._transform_tool not in ("move", "scale") or self._sketch_mode:
            return None
        center = self._selection_center()
        if center is None:
            return None
        origin = self.camera.project(center, self.width(), self.height())
        per_px = 2.0 * self.camera.distance * math.tan(math.radians(self.camera.fov) / 2.0) / max(self.height(), 1)
        length = max(10.0, min(600.0, 105.0 * per_px))
        out = []
        for index, axis in enumerate(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))):
            end_world = (center[0] + axis[0] * length, center[1] + axis[1] * length, center[2] + axis[2] * length)
            end = self.camera.project(end_world, self.width(), self.height())
            dx, dy = end.x() - origin.x(), end.y() - origin.y()
            screen_len = math.hypot(dx, dy)
            if screen_len < 1e-3:
                unit = QPointF(0, -1)
            else:
                unit = QPointF(dx / screen_len, dy / screen_len)
            out.append({
                "index": index,
                "axis": axis,
                "origin": origin,
                "end": end,
                "unit": unit,
                "screen_len": screen_len,
                "world_len": length,
            })
        return out

    def _gizmo_hit(self, pos: QPointF) -> int | None:
        best = None
        for item in self._gizmo_geometry() or []:
            a, b = item["origin"], item["end"]
            dx, dy = b.x() - a.x(), b.y() - a.y()
            length2 = dx * dx + dy * dy
            if length2 < 1e-9:
                continue
            t = max(0.0, min(1.0, ((pos.x() - a.x()) * dx + (pos.y() - a.y()) * dy) / length2))
            dist = math.hypot(pos.x() - (a.x() + t * dx), pos.y() - (a.y() + t * dy))
            if dist <= 9.0 and (best is None or dist < best[0]):
                best = (dist, item["index"])
        return best[1] if best else None

    def _start_axis_move(self, index: int, pos: QPointF) -> None:
        items = self._gizmo_geometry() or []
        if index >= len(items):
            return
        item = items[index]
        self._begin_edit()
        self._axis_drag = item
        self._axis_drag_index = index
        self._press_pos = pos
        self._last_pos = pos
        self._moved = False
        self._initial_positions = {o.id: o.position for o in self.scene.selected}
        self._initial_rotations = {o.id: o.rotation for o in self.scene.selected}
        self._initial_scales = {o.id: o.scale for o in self.scene.selected}
        self._action = "move_axis"
        self._begin_interaction()
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def _drag_axis(self, pos: QPointF) -> None:
        item = self._axis_drag
        if item is None or item["screen_len"] < 3.0:
            return
        dx = pos.x() - self._press_pos.x()
        dy = pos.y() - self._press_pos.y()
        projected = dx * item["unit"].x() + dy * item["unit"].y()
        delta = projected / item["screen_len"] * item["world_len"]
        if self._snap_enabled:
            delta = round(delta / self._snap_step) * self._snap_step
        axis = item["axis"]
        for obj in self.scene.selected:
            base = self._initial_positions.get(obj.id)
            if base:
                obj.position = (
                    base[0] + axis[0] * delta,
                    base[1] + axis[1] * delta,
                    base[2] + axis[2] * delta,
                )
        if abs(delta) > 1e-6:
            self._moved = True
        self._schedule_repaint()

    def _start_axis_scale(self, index: int, pos: QPointF) -> None:
        items = self._gizmo_geometry() or []
        if index >= len(items):
            return
        item = items[index]
        self._begin_edit()
        self._axis_drag = item
        self._axis_drag_index = index
        self._press_pos = pos
        self._last_pos = pos
        self._moved = False
        self._initial_positions = {o.id: o.position for o in self.scene.selected}
        self._initial_scales = {o.id: o.scale for o in self.scene.selected}
        self._action = "scale_axis"
        self._begin_interaction()
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def _drag_axis_scale(self, pos: QPointF) -> None:
        item = self._axis_drag
        if item is None or item["screen_len"] < 3.0:
            return
        dx = pos.x() - self._press_pos.x()
        dy = pos.y() - self._press_pos.y()
        projected = dx * item["unit"].x() + dy * item["unit"].y()
        factor = clamp(1.0 + projected / item["screen_len"] * 0.85, 0.05, 20.0)
        axis_index = item["index"]
        for obj in self.scene.selected:
            base = self._initial_scales.get(obj.id)
            if base:
                scale = [base[0], base[1], base[2]]
                scale[axis_index] = max(0.02, base[axis_index] * factor)
                obj.scale = (scale[0], scale[1], scale[2])
        if abs(factor - 1.0) > 1e-4:
            self._moved = True
        self._schedule_repaint()

    def _sketch_pull_geometry(self) -> tuple[Object3D, QPointF, QPointF] | None:
        if self._sketch_mode or self._transform_tool != "select":
            return None
        if len(self.scene.selected) != 1:
            return None
        obj = self.scene.selected[0]
        if obj.mesh.kind != "sketch":
            return None
        lo, hi = obj.world_bounds()
        center = ((lo[0] + hi[0]) / 2, obj.position[1], (lo[2] + hi[2]) / 2)
        origin = self.camera.project(center, self.width(), self.height())
        end = QPointF(origin.x(), origin.y() - 108.0)
        return obj, origin, end

    def _sketch_pull_hit(self, pos: QPointF) -> bool:
        geom = self._sketch_pull_geometry()
        if geom is None:
            return False
        _obj, a, b = geom
        dx, dy = b.x() - a.x(), b.y() - a.y()
        length2 = dx * dx + dy * dy
        if length2 < 1e-9:
            return False
        t = max(0.0, min(1.0, ((pos.x() - a.x()) * dx + (pos.y() - a.y()) * dy) / length2))
        return math.hypot(pos.x() - (a.x() + t * dx), pos.y() - (a.y() + t * dy)) <= 11.0

    def _start_sketch_pull(self, pos: QPointF) -> None:
        geom = self._sketch_pull_geometry()
        if geom is None:
            return
        obj, _origin, _end = geom
        self._sketch_pull_drag = {"sketch": obj, "start_y": pos.y()}
        self._sketch_pull_height = 0.0
        self._press_pos = pos
        self._last_pos = pos
        self._action = "pull_sketch"
        self._begin_interaction()
        self.setCursor(Qt.CursorShape.SizeVerCursor)

    def _drag_sketch_pull(self, pos: QPointF) -> None:
        drag = self._sketch_pull_drag
        if not drag:
            return
        per_px = 2.0 * self.camera.distance * math.tan(math.radians(self.camera.fov) / 2.0) / max(self.height(), 1)
        height = max(0.0, (drag["start_y"] - pos.y()) * per_px)
        if self._snap_enabled:
            height = round(height / self._snap_step) * self._snap_step
        self._sketch_pull_height = min(2000.0, height)
        self._schedule_repaint()

    def _finish_sketch_pull(self) -> None:
        drag = self._sketch_pull_drag
        height = self._sketch_pull_height
        self._sketch_pull_drag = None
        self._action = None
        self._sketch_pull_height = 0.0
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if not drag or height <= 0.5:
            self.update()
            return
        sketch = drag["sketch"]
        profiles = sketch_world_profiles(sketch)
        if not profiles:
            self.update()
            return
        if self.history:
            self.history.begin()
        created: list[Object3D] = []
        palette = [DEFAULT_OBJECT_COLOR]
        base_y = sketch.position[1]
        for i, profile in enumerate(profiles):
            if profile.area <= 1e-5:
                continue
            try:
                mesh, center = extrude_profile(profile, height)
            except Exception:
                continue
            obj = Object3D(
                name=self.scene.next_name("草图拉伸"),
                mesh=mesh,
                position=(center[0], base_y + height / 2.0, center[2]),
                color=palette[0],
            )
            self.scene.add(obj, select=False)
            created.append(obj)
        if not created:
            if self.history:
                self.history.cancel()
            self.update()
            return
        self.scene.selected_ids = {o.id for o in created}
        if self.history:
            self.history.commit()
        self.scene.dirty = True
        self.renderer.invalidate_cache()
        self._notify_selection()
        self._notify_object_changed()
        self.structure_changed.emit()
        self.toast_requested.emit(f"已按轴向拉伸草图 · {height:.1f} mm", "success")

    def _selection_screen_rect(self) -> QRectF:
        selected = self.scene.selected
        if not selected:
            return QRectF()
        left = top = 1e20
        right = bottom = -1e20
        for obj in selected:
            lo, hi = obj.world_bounds()
            for x in (lo[0], hi[0]):
                for y in (lo[1], hi[1]):
                    for z in (lo[2], hi[2]):
                        pt = self.camera.project((x, y, z), self.width(), self.height())
                        left = min(left, pt.x())
                        top = min(top, pt.y())
                        right = max(right, pt.x())
                        bottom = max(bottom, pt.y())
        if left > right:
            return QRectF()
        return QRectF(QPointF(left, top), QPointF(right, bottom)).adjusted(-6, -6, 6, 6)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self._fillet_panel is not None:
            self.cancel_fillet()
        self.setFocus()
        self._press_pos = event.position()
        self._last_pos = event.position()
        self._moved = False
        if self._anim_timer.isActive():
            self._anim_timer.stop()
        button = event.button()
        if button == Qt.MouseButton.MiddleButton or (
            button == Qt.MouseButton.LeftButton and self._nav_tool == "pan"
        ):
            self._action = "pan"
            self._begin_interaction()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if button == Qt.MouseButton.RightButton or (
            button == Qt.MouseButton.LeftButton and self._nav_tool == "orbit"
        ):
            self._action = "orbit"
            self._begin_interaction()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if button == Qt.MouseButton.LeftButton and self._nav_tool == "zoom":
            self._action = "zoom"
            self._begin_interaction()
            self._initial_distance = self.camera.distance
            return
        if button != Qt.MouseButton.LeftButton:
            return

        if self._sketch_mode:
            if self._sketch_tool == "polyline":
                self._sketch_click(event.position())
            else:
                had_start = self._sketch_start is not None
                self._sketch_click(event.position())
                # First click starts either a click-click rectangle/circle or
                # a drag; the second click or a release-to-drag commits it.
                self._sketch_dragging = (not had_start) and self._sketch_start is not None
                self._sketch_drag_moved = False
                self._sketch_press_pos = event.position()
            event.accept()
            return

        if self._transform_tool == "select" and self._sketch_pull_hit(event.position()):
            self._start_sketch_pull(event.position())
            event.accept()
            return

        if self._transform_tool == "move" and self.scene.selected:
            axis = self._gizmo_hit(event.position())
            if axis is not None:
                self._start_axis_move(axis, event.position())
                event.accept()
                return
        if self._transform_tool == "scale" and self.scene.selected:
            axis = self._gizmo_hit(event.position())
            if axis is not None:
                self._start_axis_scale(axis, event.position())
                event.accept()
                return

        hit = self.pick_object(event.position().x(), event.position().y())
        if hit is None:
            hit = self.pick_sketch(event.position().x(), event.position().y())
        modifiers = event.modifiers()
        additive = bool(modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier | Qt.KeyboardModifier.ShiftModifier))
        if self._transform_tool in ("move", "rotate", "scale"):
            # With a transform tool active, the whole selection bounding box is
            # grabbable. This mirrors 123D's manipulator and makes thin shapes
            # and multi-selections practical to drag.
            if self.scene.selected and self._selection_screen_rect().contains(event.position()):
                self._start_object_transform(event)
                return
            if hit is None:
                self.clear_selection()
                return
            if not additive:
                self.scene.select(hit)
            else:
                self.scene.select(hit, additive=True)
            self._notify_selection()
            self._start_object_transform(event)
            return

        if hit is None:
            if not additive:
                self.clear_selection()
            return
        self.scene.select(hit, additive=additive)
        self._notify_selection()

    def _start_object_transform(self, event) -> None:
        self._press_ground = self.camera.ground_hit(event.position().x(), event.position().y(), self.width(), self.height())
        self._initial_positions = {o.id: o.position for o in self.scene.selected}
        self._initial_rotations = {o.id: o.rotation for o in self.scene.selected}
        self._initial_scales = {o.id: o.scale for o in self.scene.selected}
        if self._transform_tool == "move":
            self._action = "move_object"
        elif self._transform_tool == "rotate":
            self._action = "rotate_object"
        else:
            self._action = "scale_object"
        self._begin_interaction()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        dx = pos.x() - self._last_pos.x()
        dy = pos.y() - self._last_pos.y()
        if self._sketch_mode and self._action is None:
            point = self._sketch_ground_point(pos)
            if point != self._sketch_cursor:
                self._sketch_cursor = point
                self._schedule_repaint()
            if self._sketch_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
                if math.hypot(pos.x() - self._sketch_press_pos.x(), pos.y() - self._sketch_press_pos.y()) > 8.0:
                    self._sketch_drag_moved = True
        if self._action:
            if abs(dx) + abs(dy) > 0:
                self._moved = True
            self._begin_interaction()
        if self._action == "orbit":
            self.camera.yaw -= dx * 0.34
            self.camera.pitch = clamp(self.camera.pitch + dy * 0.27, -8.0, 86.5)
            self.view_cube.refresh()
            self._schedule_repaint()
        elif self._action == "pan":
            _, _forward, right, up = self.camera.basis()
            world_per_px = 2.0 * self.camera.distance * math.tan(math.radians(self.camera.fov) / 2) / max(self.height(), 1)
            self.camera.target = v_add(
                self.camera.target,
                v_add(v_mul(right, -dx * world_per_px), v_mul(up, dy * world_per_px)),
            )
            self.view_cube.refresh()
            self._schedule_repaint()
        elif self._action == "zoom":
            self.camera.distance = clamp(self._initial_distance * math.exp(dy * 0.011), 35.0, 2400.0)
            self.view_cube.refresh()
            self._schedule_repaint()
        elif self._action == "move_axis":
            self._drag_axis(pos)
        elif self._action == "scale_axis":
            self._drag_axis_scale(pos)
        elif self._action == "pull_sketch":
            self._drag_sketch_pull(pos)
        elif self._action == "move_object":
            self._drag_move(event, dx, dy)
        elif self._action == "rotate_object":
            self._drag_rotate(dx, dy)
        elif self._action == "scale_object":
            self._drag_scale(dy)
        self._last_pos = pos

    def _drag_move(self, event, dx: float, dy: float) -> None:
        ground = self.camera.ground_hit(event.position().x(), event.position().y(), self.width(), self.height())
        if ground is None or self._press_ground is None:
            return
        self._begin_edit()
        delta_x = self._snap(ground[0] - self._press_ground[0])
        delta_z = self._snap(ground[2] - self._press_ground[2])
        vertical = 0.0
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            world_per_px = 2.0 * self.camera.distance * math.tan(math.radians(self.camera.fov) / 2) / max(self.height(), 1)
            vertical = self._snap(-dy * world_per_px)
        for obj in self.scene.selected:
            base = self._initial_positions.get(obj.id)
            if base:
                obj.position = (base[0] + delta_x, base[1] + vertical, base[2] + delta_z)
        self._schedule_repaint()

    def _drag_rotate(self, dx: float, dy: float) -> None:
        self._begin_edit()
        angle = dx * 0.6
        if self._snap_enabled:
            angle = round(angle / 5.0) * 5.0
        for obj in self.scene.selected:
            base = self._initial_rotations.get(obj.id)
            if base:
                obj.rotation = (base[0], base[1] + angle, base[2])
        self._schedule_repaint()

    def _drag_scale(self, dy: float) -> None:
        self._begin_edit()
        factor = clamp(math.exp(-dy * 0.009), 0.05, 20.0)
        for obj in self.scene.selected:
            base = self._initial_scales.get(obj.id)
            if base:
                obj.scale = (base[0] * factor, base[1] * factor, base[2] * factor)
        self._schedule_repaint()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._action == "pull_sketch":
            self._finish_sketch_pull()
            self._moved = False
            self._press_ground = None
            self._interaction_timer.start(90)
            self._last_pos = event.position()
            super().mouseReleaseEvent(event)
            return
        if (
            self._sketch_mode
            and self._sketch_dragging
            and self._sketch_drag_moved
            and self._action is None
            and self._sketch_tool in ("rectangle", "circle", "polygon")
        ):
            self._sketch_click(event.position())
        if self._sketch_mode:
            self._sketch_dragging = False
            self._sketch_drag_moved = False
        if self._action in ("move_object", "rotate_object", "scale_object", "move_axis", "scale_axis"):
            self._commit_edit(self._moved)
            self._axis_drag = None
            self._axis_drag_index = -1
        if self._action:
            self._interaction_timer.start(90)
        self._action = None
        self._moved = False
        self._press_ground = None
        if self._sketch_mode:
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif self._nav_tool:
            cursor = {
                "pan": Qt.CursorShape.OpenHandCursor,
                "orbit": Qt.CursorShape.OpenHandCursor,
                "zoom": Qt.CursorShape.SizeVerCursor,
            }.get(self._nav_tool, Qt.CursorShape.ArrowCursor)
            self.setCursor(cursor)
        elif self._transform_tool != "select":
            self.setCursor(Qt.CursorShape.SizeAllCursor if self._transform_tool == "move" else Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event) -> None:  # noqa: N802
        if self._anim_timer.isActive():
            self._anim_timer.stop()
        delta = event.angleDelta().y()
        if delta:
            self._begin_interaction()
            self.camera.distance = clamp(self.camera.distance * math.exp(-delta / 900.0), 35.0, 2400.0)
            self.view_cube.refresh()
            self._schedule_repaint()
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if self._sketch_mode:
            if event.button() == Qt.MouseButton.LeftButton and self._sketch_tool == "polyline":
                self._finish_polyline()
                event.accept()
                return
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self.pick_object(event.position().x(), event.position().y())
            if hit is not None:
                self.scene.select(hit)
                self._notify_selection()
                self.frame_selection()
            else:
                self.clear_selection()
                self.fit_view()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key = event.key()
        if self._sketch_mode:
            if key == Qt.Key.Key_Escape:
                if self._sketch_start is not None or self._sketch_points:
                    self._sketch_start = None
                    self._sketch_points = []
                    self._sketch_dragging = False
                    self._sketch_drag_moved = False
                    self.update()
                else:
                    self.exit_sketch_mode()
                event.accept()
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self._sketch_tool == "polyline":
                    self._finish_polyline()
                event.accept()
                return
            if key == Qt.Key.Key_Backspace:
                if self._sketch_points:
                    self._sketch_points.pop()
                elif self._sketch_profiles:
                    self._sketch_profiles.pop()
                    self.sketch_bar.set_profiles_ready(bool(self._sketch_profiles))
                    self._sync_persisted_sketch()
                self.update()
                event.accept()
                return
            if key == Qt.Key.Key_Delete:
                if self._sketch_profiles:
                    self._sketch_profiles.pop()
                    self.sketch_bar.set_profiles_ready(bool(self._sketch_profiles))
                    self._sync_persisted_sketch()
                    self.update()
                event.accept()
                return
        if key == Qt.Key.Key_Escape:
            if self._action:
                self._action = None
                self.set_transform_tool("select")
            else:
                self.set_transform_tool("select")
            event.accept()
            return
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected()
            event.accept()
            return
        step = self._snap_step
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            step *= 10.0
        dx = dy = dz = 0.0
        if key == Qt.Key.Key_Left:
            dx = -step
        elif key == Qt.Key.Key_Right:
            dx = step
        elif key == Qt.Key.Key_Up:
            dz = -step
        elif key == Qt.Key.Key_Down:
            dz = step
        elif key == Qt.Key.Key_PageUp:
            dy = step
        elif key == Qt.Key.Key_PageDown:
            dy = -step
        if dx or dy or dz:
            self.nudge_selected(dx, dy, dz)
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------
    # Layout / paint
    # ------------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        self.view_cube.setGeometry(w - 142, 8, 126, 146)
        self.view_toolbar.setGeometry(w - 58, 164, 44, self.view_toolbar.height())
        self.snap_chip.setGeometry(w - theme.px(186), h - theme.px(35), theme.px(92), theme.px(26))
        self.units_chip.setGeometry(w - theme.px(88), h - theme.px(35), theme.px(82), theme.px(26))
        self.hint.setGeometry(theme.px(14), h - theme.px(29), self.hint.width(), theme.px(22))
        self.context.move((w - self.context.width()) // 2, h - theme.px(56))
        self.sketch_bar.setGeometry(theme.px(16), theme.px(12), self.sketch_bar.width(), self.sketch_bar.height())
        self._layout_fillet_panel()
        self._layout_pattern_panel()
        self._layout_shell_panel()
        self._layout_chamfer_panel()
        self._layout_text_panel()
        self._layout_split_panel()
        self._layout_pull_panel()
        self._layout_loft_panel()
        self._layout_sketch_extrude_panel()

    def set_corner_radius(self, radius: int) -> None:
        self._corner_radius = max(0, int(radius))
        self.update()

    def set_right_corner_rounded(self, rounded: bool) -> None:
        self._right_corner_rounded = bool(rounded)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        if self._corner_radius > 0:
            r = self._corner_radius
            path = QPainterPath()
            path.moveTo(0, 0)
            path.lineTo(self.width(), 0)
            if self._right_corner_rounded:
                path.lineTo(self.width(), self.height() - r)
                path.quadTo(self.width(), self.height(), self.width() - r, self.height())
            else:
                path.lineTo(self.width(), self.height())
            path.lineTo(r, self.height())
            path.quadTo(0, self.height(), 0, self.height() - r)
            path.lineTo(0, 0)
            path.closeSubpath()
            p.setClipPath(path)

        if self._sketch_mode:
            # The 3D content is static while drawing; cache it and only repaint
            # the lightweight 2D sketch overlay on mouse movement.
            cam = self.camera
            sig = tuple((o.id, o.position, o.rotation, o.scale, o.visible, id(o.mesh)) for o in self.scene.objects)
            key = (
                self.width(), self.height(), self.devicePixelRatioF(),
                round(cam.yaw, 4), round(cam.pitch, 4), round(cam.distance, 4), cam.target, cam.ortho,
                self.renderer.options.display_mode, self.renderer.options.show_grid,
                self.renderer.options.show_shadows, self.renderer.options.interactive, sig,
                self._corner_radius, self._right_corner_rounded,
            )
            if self._sketch_cache is None or self._sketch_cache_key != key:
                dpr = self.devicePixelRatioF()
                cache = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
                cache.setDevicePixelRatio(dpr)
                cp = QPainter(cache)
                self.renderer.paint(cp, QRectF(0, 0, self.width(), self.height()), cam, self.scene)
                cp.end()
                self._sketch_cache = cache
                self._sketch_cache_key = key
            p.drawPixmap(0, 0, self._sketch_cache)
        else:
            self.renderer.options.show_empty_state = (
                not any(o.visible for o in self.scene.objects) and not self.has_visible_sketches()
            )
            self.renderer.paint(p, QRectF(self.rect()), self.camera, self.scene)
        self._paint_sketch(p)
        self._paint_gizmo(p)
        self._paint_sketch_pull(p)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.view_cube.raise_()
        self.view_toolbar.raise_()
        self.snap_chip.raise_()
        self.units_chip.raise_()
        self.hint.raise_()
        self.sketch_bar.raise_()
