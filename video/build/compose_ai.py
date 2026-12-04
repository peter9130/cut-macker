"""AI-focused Cut-Macker promo: 4K60, 52 s, mostly about MCP + parametric AI.

Reuses the drawing/compression helpers of ``compose.py`` but has its own
timeline, so the original feature-focused promo stays reproducible.

    PROMO_SCALE=2 PROMO_FPS=60 PROMO_CLIPS=clips4k python3 video/build/compose_ai.py
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose as base  # noqa: E402
from compose import (  # noqa: E402
    F,
    FAINT,
    FONT_CJK_B,
    FONT_CJK_R,
    FONT_LATIN_D,
    FONT_LATIN_H,
    H,
    INK,
    INK_SOFT,
    LAV,
    LAV_DEEP,
    LAV_LIGHT,
    LAV_PALE,
    MINT,
    MUTED,
    PAPER,
    PEACH,
    ROSE,
    S,
    SDraw,
    W,
    chroma_line,
    clamp,
    draw_wire_cube,
    ease_out,
    flash_frame,
    gradient_text,
    lerp,
    make_dark_bg,
    make_light_bg,
    paste_card,
    paste_text,
    shockwave,
    span,
    speed_streaks,
)

ROOT = Path("/Volumes/asd/cut-macker")
BUILD = ROOT / "video/build"
CLIPS = BUILD / os.environ.get("PROMO_CLIPS", "clips4k")
FRAMES = BUILD / "frames_ai"
FPS = int(os.environ.get("PROMO_FPS", "60"))
DURATION = 52.0

CLIPMAP: dict = {}


class Clip:
    def __init__(self, name, meta):
        self.name = name
        self.dir = CLIPS / name
        self.meta = meta
        self.n = len(meta["times"])
        self.fps = meta["fps"]
        self._idx = -1
        self._img = None

    def frame(self, t):
        idx = max(0, min(self.n - 1, int(round(t * self.fps))))
        if idx != self._idx:
            self._img = Image.open(self.dir / f"{idx:05d}.jpg").convert("RGB")
            self._idx = idx
        return self._img


def load_clips():
    for meta_path in sorted(CLIPS.glob("*.json")):
        meta = json.loads(meta_path.read_text())
        CLIPMAP[meta["name"]] = Clip(meta["name"], meta)


# ------------------------------------------------------------------ assets
DARK_BG = None
LIGHT_BG = None
LIGHT_BG_2 = None
ICON = None
QR = None
GRAIN = None
VIGNETTE = None
FONT_MONO = None


def init_assets():
    global DARK_BG, LIGHT_BG, LIGHT_BG_2, ICON, QR, GRAIN, VIGNETTE, FONT_MONO
    base.init_assets()
    DARK_BG = base.make_dark_bg()
    LIGHT_BG = base.make_light_bg(0)
    LIGHT_BG_2 = base.make_light_bg(1)
    ICON = Image.open(ROOT / "video/assets/icon.png").convert("RGBA")
    QR = Image.open(ROOT / "video/assets/qq-qr.png").convert("RGBA")
    GRAIN = base.GRAIN
    VIGNETTE = base.VIGNETTE
    try:
        FONT_MONO = ("/System/Library/Fonts/Menlo.ttc", 0)
        F(FONT_MONO, 10)
    except Exception:  # pragma: no cover - fallback when Menlo is missing
        FONT_MONO = FONT_LATIN_D


# ------------------------------------------------------------------ scenes
def scene_intro(img, t):
    d = SDraw(img)
    draw_wire_cube(img, 1380, 330, 300, yaw=t * 0.5 + 0.5, pitch=0.44, color=(201, 183, 236, 46), width=2)
    draw_wire_cube(img, 480, 860, 200, yaw=-t * 0.4, pitch=0.55, color=(201, 183, 236, 30), width=2)

    p1 = ease_out(span(t, 0.2, 0.8))
    p2 = ease_out(span(t, 0.55, 1.15))
    paste_text(img, (150, 300), "现在，", F(FONT_CJK_B, 104), (233, 226, 245), tracking=10, alpha=p1)
    chroma_line(img, (150, 400), "建模交给 AI", F(FONT_CJK_B, 140), WHITE_TEXT, tracking=6, alpha=p2, anchor="la")

    p3 = ease_out(span(t, 1.2, 1.8))
    chips = ["MCP · 20 个工具", "stdio · JSON-RPC", "DeepSeek 大肥鱼"]
    x = 152
    for chip in chips:
        tw = base.tracked_width(chip, F(FONT_CJK_R, 34), 1.5)
        d.rounded_rectangle((x, 640, x + tw + 44, 700), radius=30, fill=(58, 44, 88, 200),
                            outline=(168, 148, 210, 110), width=1)
        paste_text(img, (x + 22, 657), chip, F(FONT_CJK_R, 34), (236, 228, 252), tracking=1.5, alpha=p3)
        x += tw + 68

    p4 = ease_out(span(t, 2.0, 2.6))
    paste_text(img, (152, 812), "CUT-MACKER  ·  v0.16.2  ·  GPL-3.0", F(FONT_CJK_R, 30), FAINT, tracking=3, alpha=p4)


WHITE_TEXT = (255, 255, 255)


def scene_panel(img, t, g):
    clip = CLIPMAP["ai_panel"]
    frame = clip.frame(0.2 + t * 0.9)
    zoom = 1.12 + 0.02 * t
    paste_card(img, frame, (150, 236, 1770, 1014), radius=26, zoom=zoom, pan=(0, 0))
    p = ease_out(span(t, 0.1, 0.5))
    paste_text(img, (960, 74), "连上任意 MCP 客户端", F(FONT_CJK_B, 76), WHITE_TEXT, tracking=4, anchor="ma", alpha=p)
    p2 = ease_out(span(t, 0.5, 0.9))
    paste_text(img, (960, 172), "Claude Code · Codex · Cursor —— 复制一条命令即可", F(FONT_CJK_R, 34), (196, 186, 218), tracking=2, anchor="ma", alpha=p2)


TERMINAL_LINES = [
    ("$ claude mcp add cut-macker -- python -m cutmacker.mcp", (186, 214, 198)),
    ("✓ connected  ·  20 tools  ·  stdio", (150, 200, 235)),
    ("→ add_primitive   {kind: box, width: 60, depth: 60}", (216, 206, 236)),
    ("→ drill_holes     {diameter: 5, count: 4}", (216, 206, 236)),
    ("→ set_parameter   {name: width, value: 90}", (233, 196, 206)),
    ("✓ rebuilt in 118 ms", (150, 200, 235)),
    ("→ export_stl      plate.stl", (216, 206, 236)),
    ("✓ 12 384 triangles", (150, 200, 235)),
]


def scene_terminal(img, t, g):
    d = SDraw(img)
    # left: terminal card
    x0, y0, x1, y1 = 110, 150, 1046, 900
    d.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=(20, 15, 32, 232), outline=(120, 100, 170, 90), width=1)
    for i, dot in enumerate([(255, 96, 92), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((x0 + 30 + i * 32, y0 + 26, x0 + 52 + i * 32, y0 + 48), fill=dot + (220,))
    paste_text(img, (x0 + 150, y0 + 24), "cut-macker  ·  mcp", F(FONT_MONO, 28), (150, 140, 175), tracking=0)

    total_chars = sum(len(line) for line, _ in TERMINAL_LINES)
    typed = int(clamp((t - 0.35) / 6.2, 0.0, 1.0) * total_chars)
    cursor_left = 0
    y = y0 + 96
    for line, color in TERMINAL_LINES:
        if typed <= 0:
            break
        shown = line[: typed]
        paste_text(img, (x0 + 36, y), shown, F(FONT_MONO, 23), color, tracking=0)
        typed -= len(line)
        cursor_left = y
        cursor_text = shown
        y += 82

    # blinking cursor on the active line
    if cursor_left and int(t * 2.2) % 2 == 0:
        cx = x0 + 36 + base.tracked_width(cursor_text, F(FONT_MONO, 23), 0)
        d.rectangle((min(cx + 4, x1 - 40), cursor_left + 2, min(cx + 4, x1 - 40) + 12, cursor_left + 30),
                    fill=(230, 220, 250))

    # right: the model being built by those calls
    clip = CLIPMAP["ai_param"]
    frame = clip.frame(0.4 + t * 1.05)
    paste_card(img, frame, (1060, 250, 1820, 760), radius=24, zoom=1.06)
    p = ease_out(span(t, 0.4, 1.0))
    paste_text(img, (1440, 152), "AI 调用的是同一套几何内核", F(FONT_CJK_B, 40), WHITE_TEXT, tracking=2, anchor="ma", alpha=p)
    p2 = ease_out(span(t, 0.9, 1.4))
    paste_text(img, (1440, 812), "每个工具调用都会真的改模型，进撤销栈", F(FONT_CJK_R, 30), (192, 182, 214), tracking=1.5, anchor="ma", alpha=p2)

    p3 = ease_out(span(t, 6.6, 7.2))
    paste_text(img, (960, 972), "不需要打开窗口 —— 服务器可跑在任意机器上", F(FONT_CJK_R, 28), FAINT, tracking=2, anchor="ma", alpha=p3)


def scene_param(img, t, g):
    clip = CLIPMAP["ai_param"]
    # clip is 8 s; stretch to 10 s of story time
    frame = clip.frame(min(7.9, t * 0.8))
    paste_card(img, frame, (0, 0, 1920, 1080), radius=0, zoom=1.03, shadow=False, alpha=1.0)

    labels = [
        (0.2, 2.6, "改一个参数"),
        (2.6, 5.6, "整条历史重新生成"),
        (5.6, 9.8, "不是拉伸变形 —— 是重新建模"),
    ]
    for a, b, text in labels:
        p = ease_out(span(t, a, a + 0.35)) * (1.0 - ease_out(span(t, b - 0.3, b)))
        if p <= 0.01:
            continue
        d = SDraw(img)
        tw = base.tracked_width(text, F(FONT_CJK_B, 68), 3)
        d.rounded_rectangle((92, 88, 92 + tw + 64, 196), radius=22, fill=(24, 18, 38, 210))
        paste_text(img, (124, 112), text, F(FONT_CJK_B, 68), WHITE_TEXT, tracking=3, alpha=p)

    p = ease_out(span(t, 6.2, 6.6))
    paste_text(img, (960, 986), "参数 → 表达式 → 特征重放   ·   全程可撤销", F(FONT_CJK_R, 30), (70, 58, 92),
               tracking=2, anchor="ma", alpha=p)


SPEED = [
    ("20 个 MCP 工具", "图元 · 扫掠 · 打孔 · 布尔", LAV_LIGHT),
    ("stdio + JSON-RPC", "任何客户端都能接", (150, 200, 235)),
    ("SHA-256 校验", "每个下载都验过", MINT),
    ("参数化重建", "改一处，全模型跟上", PEACH),
    ("扫掠成型", "沿路径拉出实体", LAV_LIGHT),
    ("打孔 · 螺纹", "沉头、通孔、螺距", ROSE),
    ("STL 导出", "直接进切片软件", MINT),
    ("完全离线", "建模不用联网", (150, 200, 235)),
    ("macOS / Windows / Linux", "四平台原生包", PEACH),
    ("免费开源", "GPL-3.0", MINT),
    ("安装包内置 --mcp", "装完就能接 AI", LAV_LIGHT),
    ("DeepSeek 大肥鱼", "用对话建模", ROSE),
]


def scene_speed(img, t, idx):
    item = SPEED[idx]
    title, sub, accent = item
    d = SDraw(img)
    p = 0.25 + 0.75 * ease_out(span(t, 0.0, 0.18))
    rise = (1 - p) * 40
    # accent bar
    d.rounded_rectangle((132, 300 + rise, 132 + 8, 720 + rise), radius=4, fill=accent + (int(230 * p),))
    paste_text(img, (188, 336 + rise), f"{idx + 1:02d}", F(FONT_LATIN_H, 46), accent, tracking=3, alpha=p)
    paste_text(img, (188, 408 + rise), title, F(FONT_CJK_B, 104), WHITE_TEXT, tracking=3, alpha=p)
    paste_text(img, (192, 560 + rise), sub, F(FONT_CJK_R, 40), (196, 186, 218), tracking=2, alpha=p)

    # clip thumbnail on the right
    clip = CLIPMAP[["ai_param", "ai_panel", "hero"][idx % 3]]
    frame = clip.frame(0.6 + t * 2.2)
    paste_card(img, frame, (1150, 300, 1800, 800), radius=22, zoom=1.1 + 0.02 * t, alpha=p)

    # beat dots
    for i in range(12):
        active = i == idx
        cx = 132 + i * 34
        d.ellipse((cx, 892, cx + (16 if active else 9), 892 + (16 if active else 9)),
                  fill=(accent if active else (110, 100, 135)) + (int(255 if active else 120),))


def scene_free(img, t, g):
    p = ease_out(span(t, 0.1, 0.6))
    paste_text(img, (960, 210), "免费 · 开源 · 离线", F(FONT_CJK_B, 120), INK, tracking=6, anchor="ma", alpha=p)
    p2 = ease_out(span(t, 0.5, 1.0))
    paste_text(img, (960, 380), "没有订阅、没有账号、没有云端依赖；GPL-3.0，源码全公开", F(FONT_CJK_R, 40), INK_SOFT, tracking=1.5, anchor="ma", alpha=p2)

    chips = ["20 个 MCP 工具", "参数化重建", "四平台原生包", "安装包内置 --mcp"]
    total = sum(base.tracked_width(c, F(FONT_CJK_R, 34), 1) + 40 for c in chips) + 24 * (len(chips) - 1)
    x = (1920 - total) / 2
    d = SDraw(img)
    for chip in chips:
        w = base.tracked_width(chip, F(FONT_CJK_R, 34), 1) + 52
        d.rounded_rectangle((x, 520, x + w, 592), radius=36, fill=(255, 255, 255, 200),
                            outline=(150, 125, 200, 120), width=1)
        paste_text(img, (x + 26, 540), chip, F(FONT_CJK_R, 34), LAV_DEEP, tracking=1, alpha=p2)
        x += w + 24

    p3 = ease_out(span(t, 1.0, 1.5))
    paste_text(img, (960, 700), "用大肥鱼（DeepSeek）一句话把零件建出来", F(FONT_CJK_B, 58), LAV_DEEP, tracking=2, anchor="ma", alpha=p3)


def scene_cta(img, t, g):
    icon = ICON.resize((150, 150), Image.LANCZOS)
    img.alpha_composite(icon, (int(178 * S), int(120 * S)))
    p = ease_out(span(t, 0.0, 0.4))
    paste_text(img, (370, 132), "CUT-MACKER", F(FONT_LATIN_H, 84), WHITE_TEXT, tracking=6, alpha=p)
    paste_text(img, (374, 226), "淡紫色中文 3D 建模工作台  ·  MCP 内置", F(FONT_CJK_R, 32), (200, 190, 222), tracking=2, alpha=p)

    p2 = ease_out(span(t, 0.4, 0.9))
    paste_text(img, (150, 380), "用大肥鱼，", F(FONT_CJK_B, 92), WHITE_TEXT, tracking=4, alpha=p2)
    chroma_line(img, (150, 490), "一句话建模", F(FONT_CJK_B, 118), (222, 204, 255), tracking=4, alpha=p2, anchor="la")
    paste_text(img, (152, 660), "cut-macker.zoogle.ltd      github.com/peter9130/cut-macker",
               F(FONT_CJK_R, 34), (196, 186, 218), tracking=1, alpha=ease_out(span(t, 0.9, 1.3)))

    p3 = ease_out(span(t, 0.8, 1.2))
    qr = QR.resize((384, 384), Image.LANCZOS)
    img.alpha_composite(qr, (int(1396 * S), int(286 * S)))
    mask = Image.new("L", qr.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, qr.size[0], qr.size[1]), radius=24 * S, fill=int(255 * p3))
    paste_text(img, (1585, 660), "QQ 群 · 1016150102", F(FONT_CJK_R, 30), (206, 196, 228), tracking=1, anchor="ma", alpha=p3)
    paste_text(img, (960, 960), "DeepSeek（大肥鱼）· Claude Code · Codex · Cursor 均可接入", F(FONT_CJK_R, 30),
               FAINT, tracking=1.5, anchor="ma", alpha=ease_out(span(t, 1.3, 1.7)))


def render(t):
    g = t
    if t < 4.0:
        img = DARK_BG.copy()
        scene_intro(img, t)
    elif t < 8.0:
        img = DARK_BG.copy()
        scene_panel(img, t - 4.0, g)
    elif t < 20.0:
        img = DARK_BG.copy()
        scene_terminal(img, t - 8.0, g)
    elif t < 30.0:
        img = LIGHT_BG.copy()
        scene_param(img, t - 20.0, g)
    elif t < 42.0:
        img = DARK_BG.copy()
        idx = int((t - 30.0) // 1.0)
        scene_speed(img, (t - 30.0) - idx, idx)
    elif t < 48.0:
        img = LIGHT_BG.copy()
        scene_free(img, t - 42.0, g)
    else:
        img = DARK_BG.copy()
        scene_cta(img, t - 48.0, g)

    if 8.0 <= t < 8.5:
        shockwave(img, span(t, 8.0, 8.5))
    if 30.0 <= t < 30.55:
        shockwave(img, span(t, 30.0, 30.55), cy=500)

    fl = 0.0
    if 30.0 <= t < 42.0:
        lt = (t - 30.0) % 1.0
        fl = 0.26 * max(0.0, 1 - lt / 0.07)
    elif 20.0 <= t < 30.0:
        lt = (t - 20.0) % 2.0
        fl = 0.16 * max(0.0, 1 - lt / 0.09)
    if fl > 0:
        img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl))))

    img.alpha_composite(GRAIN)
    img = Image.composite(img.convert("RGB"), Image.new("RGB", (W, H), (0, 0, 0)), VIGNETTE)
    return img


def main(argv):
    init_assets()
    load_clips()
    FRAMES.mkdir(parents=True, exist_ok=True)
    only = argv[1] if len(argv) > 1 else None
    if only is None:  # a partial re-render must keep the existing frames
        for old in FRAMES.glob("*.jpg"):
            old.unlink()
    total = int(DURATION * FPS)
    for i in range(total):
        t = i / FPS
        if only:
            wanted = False
            for part in only.split(","):
                if "-" in part:
                    lo, hi = (float(v) for v in part.split("-", 1))
                    if lo - 1e-6 <= t <= hi + 1e-6:
                        wanted = True
                        break
                elif abs(t - float(part)) < 1.0 / FPS / 2:
                    wanted = True
                    break
            if not wanted:
                continue
        render(t).save(FRAMES / f"{i:05d}.jpg", "JPEG", quality=95, subsampling=1)
        if i % 150 == 0:
            print(f"frame {i}/{total} t={t:.2f}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main(sys.argv)
