"""Drive Cut-Macker offscreen and record real UI footage for the promo video."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path("/Volumes/asd/cut-macker")
sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from cutmacker.app import build_application
from cutmacker.geometry import DEFAULT_OBJECT_COLOR, Object3D, Scene, build_sample_scene, make_primitive

OUT = ROOT / "video/build" / os.environ.get("PROMO_CLIPS", "clips")
FPS = int(os.environ.get("PROMO_FPS", "30"))
DPR = int(os.environ.get("PROMO_DPR", "1"))
if DPR > 1:
    os.environ["QT_SCALE_FACTOR"] = str(DPR)
W, H = 1920, 1080

app, win, args = build_application(["--size", f"{W}x{H}", "--ui-scale", "1.12"])
win.resize(W, H)
win.show()
app.processEvents()
vp = win.viewport


def reset(scene=None):
    vp._anim_timer.stop()
    win._replace_scene(scene if scene is not None else Scene(), None)
    vp._anim_timer.stop()
    vp.camera.ortho = False
    app.processEvents()


def cam(yaw, pitch, distance, target=(0, 0, 0)):
    vp.camera.yaw = yaw
    vp.camera.pitch = pitch
    vp.camera.distance = distance
    vp.camera.target = target
    vp.view_cube.refresh()
    vp.update()


def fit():
    vp.fit_view(animate=False)
    app.processEvents()


def screen(x, z):
    pt = vp.camera.project((x, 0.02, z), vp.width(), vp.height())
    return QPoint(int(pt.x()), int(pt.y()))


def click_ground(x, z):
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, screen(x, z))


def move_ground(x, z):
    QTest.mouseMove(vp, screen(x, z))


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def seg(t, a, b):
    return ease((t - a) / (b - a)) if b > a else (1.0 if t >= b else 0.0)


class Recorder:
    def __init__(self, name):
        self.name = name
        self.dir = OUT / name
        self.dir.mkdir(parents=True, exist_ok=True)
        for old in self.dir.glob("*.jpg"):
            old.unlink()
        self.times = []

    def run(self, duration, update, overlay=None):
        # Deterministic virtual clock: one rendered frame per 1/FPS of story
        # time, independent of how long grab() takes. Every motion below is
        # driven by this clock, so playback is perfectly smooth.
        total = int(round(duration * FPS))
        for n in range(total):
            t = n / FPS
            update(t)
            app.processEvents()
            pm = win.grab()
            if overlay is not None:
                pm = overlay(pm, t)
            pm.save(str(self.dir / f"{n:05d}.jpg"), "JPEG", 93)
            self.times.append(round(t, 4))
        meta = {"name": self.name, "w": 1920 * DPR, "h": 1080 * DPR, "fps": FPS, "duration": duration, "times": self.times}
        (OUT / f"{self.name}.json").write_text(json.dumps(meta))
        print(f"{self.name}: {total} frames @{FPS}fps", flush=True)


# ---------------------------------------------------------------- hero
def clip_hero():
    scene = build_sample_scene()
    reset(scene)
    vp.camera.pitch = 16
    vp.fit_view(animate=False)
    base_d = vp.camera.distance
    vp.select_object_by_id(next(o for o in scene.objects if o.name == "陶瓷花盆").id)
    app.processEvents()

    def update(t):
        k = seg(t, 0.0, 8.0)
        cam(-30 + 34 * k, 18 - 5 * k, base_d * (1.06 - 0.10 * k), (0, 70 + 6 * k, 0))
    Recorder("hero").run(8.0, update)


# ---------------------------------------------------------------- sketch -> extrude
def clip_sketch():
    reset(Scene())
    cam(6, 58, 760, (0, 0, 0))
    app.processEvents()
    vp.enter_sketch_mode()
    app.processEvents()
    state = {"a": False, "b": False, "c": False}

    def update(t):
        if t > 0.5 and t < 1.15:
            k = seg(t, 0.5, 1.15)
            move_ground(-90 + 20 * k, -70 + 14 * k)
        if t >= 1.15 and not state["a"]:
            click_ground(-70, -56); state["a"] = True
        if t > 1.2 and t < 2.0:
            k = seg(t, 1.2, 2.0)
            move_ground(-70 + 130 * k, -56 + 100 * k)
        if t >= 2.0 and not state["b"]:
            click_ground(60, 44); state["b"] = True
        if t > 2.1 and t < 2.9:
            k = seg(t, 2.1, 2.9)
            vp.sketch_bar.height_spin.setValue(20 + 38 * k)
        if t >= 3.3 and not state["c"]:
            vp.sketch_bar.extrude_btn.click(); state["c"] = True
        if t >= 3.3 and not state.get("fit"):
            vp.fit_view(animate=False)
            state["fit"] = True
            state["d"] = vp.camera.distance
        if t > 3.4:
            k = seg(t, 3.4, 6.0)
            cam(6 - 34 * k, 58 - 40 * k, state.get("d", 700) * (1.0 - 0.18 * k), (0, 26 * k, 0))
        if t > 6.0:
            k = seg(t, 6.0, 9.0)
            cam(-28 + 22 * k, 18 + 9 * k, state.get("d", 700) * (0.82 - 0.06 * k), (0, 27, 0))
    Recorder("sketch").run(9.0, update)


# ---------------------------------------------------------------- chamfer
def clip_fillet():
    reset(Scene())
    box = Object3D("方块", make_primitive("box", {"width": 130, "height": 74, "depth": 96}), position=(0, 37, 0), color=DEFAULT_OBJECT_COLOR)
    win.scene.add(box)
    win.scene.select(box)
    vp._notify_selection()
    app.processEvents()
    vp.fit_view(animate=False)
    d = vp.camera.distance
    cam(-28, 22, d * 1.04, (0, 37, 0))
    vp.select_object_by_id(box.id)
    app.processEvents()
    vp.open_chamfer_panel()
    app.processEvents()
    state = {"applied": False, "panel": vp._chamfer_panel}

    def update(t):
        if t > 0.9 and t < 3.2:
            k = seg(t, 0.9, 3.2)
            if state["panel"] is not None:
                state["panel"].spin.setValue(2 + 10 * k)
        if t >= 3.6 and not state["applied"]:
            vp.apply_chamfer(12.0); state["applied"] = True
        if t > 3.6:
            k = seg(t, 3.8, 7.0)
            cam(-28 + 34 * k, 22 + 12 * k, d * (1.0 - 0.10 * k), (0, 37, 0))
    Recorder("fillet").run(7.0, update)


# ---------------------------------------------------------------- boolean
def clip_boolean():
    reset(Scene())
    base = Object3D("底板", make_primitive("box", {"width": 110, "height": 34, "depth": 110}), position=(0, 17, 0), color=DEFAULT_OBJECT_COLOR)
    tool = Object3D("圆柱", make_primitive("cylinder", {"radius": 30, "height": 80, "segments": 48}), position=(0, 40, 0), color="#C9B7EC")
    win.scene.add(base)
    win.scene.add(tool, select=False)
    vp.scene.selected_ids = {base.id, tool.id}
    vp._notify_selection()
    app.processEvents()
    vp.fit_view(animate=False)
    d = vp.camera.distance
    cam(-32, 26, d * 1.2, (0, 20, 0))
    state = {"done": False}

    def update(t):
        if t < 1.8:
            k = seg(t, 0.0, 1.8)
            cam(-32 + 10 * k, 26 - 4 * k, d * (1.2 - 0.05 * k), (0, 20, 0))
        if t >= 1.9 and not state["done"]:
            vp.boolean_selected("subtract"); state["done"] = True
            vp.clear_selection()
        if t > 2.0:
            k = seg(t, 2.0, 6.4)
            cam(-22 + 34 * k, 22 + 14 * k, d * (1.18 - 0.06 * k), (0, 20, 0))
    Recorder("boolean").run(6.5, update)


# ---------------------------------------------------------------- revolve
def clip_revolve():
    reset(Scene())
    cam(4, 56, 900, (0, 0, 0))
    app.processEvents()
    vp.enter_sketch_mode()
    vp._set_sketch_tool("circle")
    app.processEvents()
    state = {"a": False, "b": False, "c": False}

    def update(t):
        if t > 0.4 and t < 1.0:
            k = seg(t, 0.4, 1.0)
            move_ground(60 + 10 * k, 62)
        if t >= 1.0 and not state["a"]:
            click_ground(70, 62); state["a"] = True
        if t > 1.05 and t < 1.8:
            k = seg(t, 1.05, 1.8)
            move_ground(70 + 30 * k, 62)
        if t >= 1.8 and not state["b"]:
            click_ground(100, 62); state["b"] = True
        if t >= 2.9 and not state["c"]:
            vp._revolve_sketch("x"); state["c"] = True
            vp.clear_selection()
        if t >= 2.9 and not state.get("fit"):
            vp.fit_view(animate=False); state["fit"] = True; state["d"] = vp.camera.distance
        if t > 2.9:
            k = seg(t, 3.0, 5.0)
            cam(4 - 26 * k, 56 - 30 * k, state.get("d", 700) * (1.06 - 0.10 * k), (0, 30 * k, 0))
        if t > 5.0:
            k = seg(t, 5.0, 7.4)
            cam(-22 + 24 * k, 26 + 12 * k, state.get("d", 700) * (0.96 - 0.04 * k), (0, 55, 0))
    Recorder("revolve").run(7.5, update)


# ---------------------------------------------------------------- pattern
def clip_pattern():
    reset(Scene())
    box = Object3D("方块", make_primitive("box", {"width": 42, "height": 42, "depth": 42}), position=(0, 21, 0), color=DEFAULT_OBJECT_COLOR)
    win.scene.add(box)
    win.scene.select(box)
    vp._notify_selection()
    app.processEvents()
    vp.select_object_by_id(box.id)
    cam(-30, 24, 520, (0, 21, 0))
    app.processEvents()
    state = {"open": False, "applied": False}

    def update(t):
        if t >= 0.7 and not state["open"]:
            vp.open_pattern_panel(); state["open"] = True
        if t > 1.0 and t < 2.6:
            k = seg(t, 1.0, 2.6)
            cam(-30 + 12 * k, 24 + 6 * k, 520 - 40 * k, (0, 21, 0))
        if t >= 2.8 and not state["applied"]:
            vp.apply_pattern({"kind": "rect", "count_x": 3, "count_z": 3, "spacing_x": 56, "spacing_z": 56})
            state["applied"] = True
            vp.clear_selection()
        if t > 2.8:
            k = seg(t, 3.0, 6.0)
            vp.fit_view(animate=False)
            d = vp.camera.distance
            cam(-24 + 26 * k, 28 + 12 * k, d * (1.04 - 0.04 * k), (56, 0, 56))
    Recorder("pattern").run(6.0, update)


# ---------------------------------------------------------------- material
def clip_material():
    scene = build_sample_scene()
    reset(scene)
    pot = next(o for o in scene.objects if o.name == "陶瓷花盆")
    vp.fit_view(animate=False)
    d = vp.camera.distance
    cam(-24, 18, d * 1.16, (0, 70, 0))
    vp.select_object_by_id(pot.id)
    app.processEvents()
    colors = ["#C9B7EC", "#D9A9B4", "#8FB7A5"]
    state = {"tab": False}

    def update(t):
        if t > 0.8:
            idx = min(len(colors) - 1, int((t - 0.8) / 1.5))
            vp.apply_material(colors[idx])
        if t > 2.6 and t < 5.4:
            k = seg(t, 2.6, 5.4)
            cam(-24 + 26 * k, 18 + 12 * k, d * (1.16 - 0.08 * k), (0, 70, 0))
        if t >= 5.4:
            if not state["tab"]:
                win.sidebar._switch_tab(2); state["tab"] = True
    Recorder("material").run(6.5, update)


# ---------------------------------------------------------------- final scene (export / display)
def clip_final():
    scene = build_sample_scene()
    reset(scene)
    vp.fit_view(animate=False)
    d = vp.camera.distance
    cam(-24, 20, d * 1.2, (0, 70, 0))
    for obj in scene.objects:
        if obj.name == "培养土":
            obj.visible = False
            break
    state = {"wire": False}

    def update(t):
        k = seg(t, 0.0, 4.8)
        cam(-24 + 40 * k, 20 + 16 * k, d * (1.2 - 0.12 * k), (0, 70, 0))
        if t >= 2.2 and not state["wire"]:
            vp.cycle_display_mode(); state["wire"] = True
    Recorder("final").run(5.0, update)


# ---------------------------------------------------------------- AI: MCP panel
def clip_ai_panel():
    from cutmacker.mcp_panel import McpPanel

    scene = Scene()
    obj = scene.add_primitive("box", params={"width": 70, "height": 14, "depth": 70})
    scene.select(obj)
    reset(scene)
    vp.fit_view(animate=False)
    cam(-26, 22, vp.camera.distance * 1.12, (0, 12, 0))
    d0 = vp.camera.distance

    panel = McpPanel(win)
    panel.move((win.width() - panel.width()) // 2, (win.height() - panel.height()) // 2)
    panel.show()
    panel.raise_()
    app.processEvents()
    state = {"hidden": False}

    def overlay(pm, t):
        if not state["hidden"] and panel.isVisible():
            painter = QPainter(pm)
            painter.drawPixmap(panel.pos(), panel.grab())
            painter.end()
        return pm

    def update(t):
        k = seg(t, 0.0, 5.4)
        cam(-26 + 5 * k, 22 + 3 * k, d0 * (1.0 - 0.03 * k), (0, 12, 0))
        if t > 5.1 and not state["hidden"]:
            state["hidden"] = True
            panel.hide()

    Recorder("ai_panel").run(5.6, update, overlay=overlay)
    panel.deleteLater()


# ---------------------------------------------------------------- AI: parametric rebuild
def clip_ai_param():
    from cutmacker.build import apply_feature, rebuild, record
    from cutmacker.params import ParameterSet

    scene = Scene()
    scene.params = {"width": 40.0, "height": 10.0}
    ps = ParameterSet(scene.params)
    features = [
        ("add_primitive", {"kind": "box", "params": {"width": "width", "height": "height", "depth": "width"}, "name": "底板"}),
        ("drill_holes", {"target": "底板", "holes": [
            {"x": "width / 2 - 7", "z": "width / 2 - 7", "diameter": 5},
            {"x": "-(width / 2 - 7)", "z": "-(width / 2 - 7)", "diameter": 5},
            {"x": "width / 2 - 7", "z": "-(width / 2 - 7)", "diameter": 5},
        ], "segments": 24}),
    ]
    for op, args in features:
        apply_feature(scene, ps, op, args)
        record(scene, op, args)
    reset(scene)
    vp.fit_view(animate=False)
    cam(-34, 32, vp.camera.distance * 1.16, (0, 0, 0))
    state = {"step": 0}

    def update(t):
        # width steps 40 → 100 over 2.0–4.6 s, rebuilt at each step
        span_total = 6
        step = int(seg(t, 2.0, 4.6) * span_total)
        if step != state["step"]:
            state["step"] = step
            scene.params["width"] = 40 + step * 10.0
            rebuild(scene)
            vp.fit_view(animate=False)
        if t >= 4.6:
            k = seg(t, 4.6, 7.8)
            cam(-34 + 20 * k, 32 - 10 * k, vp.camera.distance, (0, 0, 0))

    Recorder("ai_param").run(8.0, update)


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "all"
    clips = {
        "hero": clip_hero, "sketch": clip_sketch, "fillet": clip_fillet,
        "boolean": clip_boolean, "revolve": clip_revolve, "pattern": clip_pattern,
        "material": clip_material, "final": clip_final,
        "ai_panel": clip_ai_panel, "ai_param": clip_ai_param,
    }
    for key, fn in clips.items():
        if name not in ("all", key):
            continue
        fn()
