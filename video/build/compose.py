"""Compose the Cut-Macker Bilibili promo: 1920x1080, 30 fps, 52 s.

All motion is driven by a single timeline clock at 120 BPM (beat = 0.5 s,
bar = 2 s), so cuts, type pops and the BGM land on the same grid.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path("/Volumes/asd/cut-macker")
BUILD = ROOT / "video/build"
S = int(os.environ.get("PROMO_SCALE", "2"))
CLIPS = BUILD / os.environ.get("PROMO_CLIPS", "clips4k")
FRAMES = BUILD / "frames"
W, H = 1920 * S, 1080 * S
FPS = int(os.environ.get("PROMO_FPS", "60"))
DURATION = 52.0
BPM = 120.0
BEAT = 60.0 / BPM

# ----------------------------------------------------------------- palette
INK = (30, 24, 48)
INK_SOFT = (74, 65, 96)
MUTED = (122, 112, 144)
FAINT = (168, 158, 188)
LAV = (123, 95, 181)
LAV_DEEP = (75, 53, 120)
LAV_LIGHT = (201, 183, 236)
LAV_PALE = (238, 232, 249)
MINT = (116, 169, 149)
PEACH = (216, 155, 134)
ROSE = (201, 120, 150)
PAPER = (248, 244, 253)
WHITE = (255, 255, 255)

FONT_CJK_B = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2)
FONT_CJK_R = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0)
FONT_LATIN_H = ("/System/Library/Fonts/Avenir Next.ttc", 8)
FONT_LATIN_D = ("/System/Library/Fonts/Avenir Next.ttc", 2)
FONT_DIN = ("/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", 0)

_font_cache: dict = {}


def F(spec, size):
    px = max(1, int(round(size * S)))
    key = (spec, px)
    if key not in _font_cache:
        path, index = spec
        _font_cache[key] = ImageFont.truetype(path, px, index=index)
    return _font_cache[key]


# ----------------------------------------------------------------- easing
def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def span(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= b)


def lerp(a, b, k):
    return a + (b - a) * k


def beat_pulse(t, decay=7.0):
    phase = (t * BPM / 60.0) % 1.0
    return math.exp(-decay * phase)


def bar_pulse(t, decay=4.0):
    phase = (t * BPM / 60.0 / 4.0) % 1.0
    return math.exp(-decay * phase)


# ----------------------------------------------------------------- draw helpers
def _sxy(xy):
    """Scale a point or point list from design units to render pixels."""
    if not xy:
        return xy
    if isinstance(xy[0], (int, float)):
        return [v * S for v in xy]
    return [(p[0] * S, p[1] * S) for p in xy]


class SDraw:
    """ImageDraw proxy that takes design-unit coordinates (1920x1080 space)."""

    def __init__(self, img):
        self.d = ImageDraw.Draw(img)

    def line(self, xy, fill=None, width=1, joint=None):
        self.d.line(_sxy(xy), fill=fill, width=max(1, int(round(width * S))), joint=joint)

    def rectangle(self, xy, fill=None, outline=None, width=1):
        self.d.rectangle(_sxy(xy), fill=fill, outline=outline, width=max(1, int(round(width * S))))

    def rounded_rectangle(self, xy, radius=0, fill=None, outline=None, width=1):
        self.d.rounded_rectangle(_sxy(xy), radius=radius * S, fill=fill, outline=outline,
                                 width=max(1, int(round(width * S))))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        self.d.ellipse(_sxy(xy), fill=fill, outline=outline, width=max(1, int(round(width * S))))

    def polygon(self, xy, fill=None, outline=None):
        self.d.polygon(_sxy(xy), fill=fill, outline=outline)

    def text(self, xy, *args, **kwargs):
        if "stroke_width" in kwargs:
            kwargs["stroke_width"] = int(round(kwargs["stroke_width"] * S))
        self.d.text((xy[0] * S, xy[1] * S), *args, **kwargs)


# ----------------------------------------------------------------- text
def _tracked_px(s, font, tracking):
    if not s:
        return 0.0
    return sum(font.getlength(ch) for ch in s) + tracking * S * (len(s) - 1)


def tracked_width(s, font, tracking=0.0):
    """Width in design units."""
    return _tracked_px(s, font, tracking) / S


def draw_tracked(draw, xy, s, font, fill, tracking=0.0, stroke=0, stroke_fill=None):
    """Draw in pixel space (used by text_img)."""
    x, y = xy
    for ch in s:
        draw.text((x, y), ch, font=font, fill=fill, anchor="la",
                  stroke_width=int(round(stroke)), stroke_fill=stroke_fill)
        x += font.getlength(ch) + tracking
    return x


def text_img(s, font, fill, tracking=0.0, stroke=0, stroke_fill=None):
    """Render tracked text on a transparent RGBA sprite (render pixels)."""
    asc, desc = font.getmetrics()
    stroke_px = stroke * S
    w = int(math.ceil(_tracked_px(s, font, tracking))) + int(stroke_px * 2) + 4
    h = asc + desc + int(stroke_px * 2) + 4
    img = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    draw_tracked(d, (2 + stroke_px, 2 + stroke_px), s, font, fill, tracking * S, stroke_px, stroke_fill)
    return img, asc


def paste_text(base, xy, s, font, fill, tracking=0.0, anchor="la", alpha=1.0,
               stroke=0, stroke_fill=None):
    img, asc = text_img(s, font, fill, tracking, stroke, stroke_fill)
    if alpha < 1.0:
        a = img.getchannel("A").point(lambda v: int(v * alpha))
        img.putalpha(a)
    x, y = xy[0] * S, xy[1] * S
    if anchor.startswith("m"):
        x -= img.width / 2
    elif anchor.startswith("r"):
        x -= img.width
    if "m" in anchor[1:]:
        y -= img.height / 2
    elif "b" in anchor[1:]:
        y -= img.height
    base.alpha_composite(img, (int(round(x)), int(round(y))))
    return img.width / S


def gradient_text(base, xy, s, font, top_color, bottom_color, tracking=0.0, anchor="la", alpha=1.0):
    mask, _ = text_img(s, font, (255, 255, 255, 255), tracking)
    grad = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    h = mask.height
    for yy in range(h):
        k = yy / max(1, h - 1)
        c = tuple(int(lerp(top_color[i], bottom_color[i], k)) for i in range(3)) + (255,)
        gd.line([(0, yy), (mask.width, yy)], fill=c)
    grad.putalpha(mask.getchannel("A"))
    if alpha < 1.0:
        a = grad.getchannel("A").point(lambda v: int(v * alpha))
        grad.putalpha(a)
    x, y = xy[0] * S, xy[1] * S
    if anchor.startswith("m"):
        x -= mask.width / 2
    elif anchor.startswith("r"):
        x -= mask.width
    if "m" in anchor[1:]:
        y -= mask.height / 2
    base.alpha_composite(grad, (int(round(x)), int(round(y))))


def rounded_mask(size, radius, supersample=2):
    w, h = size
    big = Image.new("L", (w * supersample, h * supersample), 0)
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, w * supersample - 1, h * supersample - 1],
                        radius * supersample, fill=255)
    return big.resize((w, h), Image.LANCZOS)


_mask_cache: dict = {}
_shadow_cache: dict = {}


def get_mask(size, radius):
    key = (size, radius)
    if key not in _mask_cache:
        _mask_cache[key] = rounded_mask(size, radius)
    return _mask_cache[key]


def get_shadow(size, radius, blur=34, alpha=120):
    """size/radius/blur in design units, returns a render-pixel shadow image."""
    key = (size, radius, blur, alpha)
    if key not in _shadow_cache:
        w, h = int(size[0] * S), int(size[1] * S)
        blur_px = int(blur * S)
        pad = blur_px * 3
        img = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([pad, pad, pad + w, pad + h], radius * S, fill=(48, 30, 78, alpha))
        img = img.filter(ImageFilter.GaussianBlur(blur_px))
        _shadow_cache[key] = (img, pad / S)
    return _shadow_cache[key]


# ----------------------------------------------------------------- footage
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
        idx = int(round(t * self.fps))
        idx = max(0, min(self.n - 1, idx))
        if idx != self._idx:
            self._img = Image.open(self.dir / f"{idx:05d}.jpg").convert("RGB")
            self._idx = idx
        return self._img


def load_clips():
    out = {}
    for meta_path in sorted(CLIPS.glob("*.json")):
        meta = json.loads(meta_path.read_text())
        out[meta["name"]] = Clip(meta["name"], meta)
    return out


CLIPMAP = {}


# ----------------------------------------------------------------- backdrop
def make_light_bg(variant=0):
    w, h = W, H
    yy = np.linspace(0, 1, h)[:, None]
    xx = np.linspace(0, 1, w)[None, :]
    top = np.array([250, 247, 254], dtype=np.float32)
    bot = np.array([233, 224, 246], dtype=np.float32)
    field = top[None, None, :] * (1 - yy[..., None]) + bot[None, None, :] * yy[..., None]
    field = np.repeat(field, w, axis=1)
    # soft radial highlight
    cx, cy = (0.24, 0.12) if variant == 0 else (0.78, 0.18)
    d = np.sqrt(((xx - cx) * 1.0) ** 2 + ((yy - cy) * 0.62) ** 2)
    glow = np.clip(1 - d / 0.62, 0, 1)[..., None] ** 2
    field = field * (1 - 0.55 * glow) + np.array([255, 253, 255]) * (0.55 * glow)
    # lavender blob lower right
    d2 = np.sqrt(((xx - 0.86) * 0.9) ** 2 + ((yy - 0.95) * 0.7) ** 2)
    blob = np.clip(1 - d2 / 0.55, 0, 1)[..., None] ** 2 * 0.35
    field = field * (1 - blob) + np.array([203, 184, 238]) * blob
    img = Image.fromarray(np.uint8(np.clip(field, 0, 255)), "RGB").convert("RGBA")
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = 96 * S
    for x in range(0, w + step, step):
        gd.line([(x, 0), (x, h)], fill=(123, 95, 181, 9), width=max(1, S))
    for y in range(0, h + step, step):
        gd.line([(0, y), (w, y)], fill=(123, 95, 181, 9), width=max(1, S))
    for x in range(0, w + step, step * 2):
        for y in range(0, h + step, step * 2):
            gd.line([(x - 5 * S, y), (x + 5 * S, y)], fill=(123, 95, 181, 18), width=max(1, S))
            gd.line([(x, y - 5 * S), (x, y + 5 * S)], fill=(123, 95, 181, 18), width=max(1, S))
    img.alpha_composite(grid)
    return img


def make_dark_bg():
    w, h = W, H
    yy = np.linspace(0, 1, h)[:, None]
    xx = np.linspace(0, 1, w)[None, :]
    top = np.array([16, 13, 24], dtype=np.float32)
    bot = np.array([36, 26, 54], dtype=np.float32)
    field = top[None, None, :] * (1 - yy[..., None]) + bot[None, None, :] * yy[..., None]
    field = np.repeat(field, w, axis=1)
    d = np.sqrt(((xx - 0.5) * 1.1) ** 2 + ((yy - 0.46) * 0.8) ** 2)
    glow = np.clip(1 - d / 0.55, 0, 1)[..., None] ** 2.2
    field = field * (1 - 0.8 * glow) + np.array([86, 62, 140]) * (0.8 * glow)
    img = Image.fromarray(np.uint8(np.clip(field, 0, 255)), "RGB").convert("RGBA")
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = 120 * S
    for x in range(0, w + step, step):
        gd.line([(x, 0), (x, h)], fill=(201, 183, 236, 12), width=max(1, S))
    for y in range(0, h + step, step):
        gd.line([(0, y), (w, y)], fill=(201, 183, 236, 12), width=max(1, S))
    img.alpha_composite(grid)
    return img


LIGHT_BG = None
LIGHT_BG_2 = None
DARK_BG = None
GRAIN = None
VIGNETTE = None


def init_assets():
    global LIGHT_BG, LIGHT_BG_2, DARK_BG, GRAIN, VIGNETTE, CLIPMAP
    CLIPMAP = load_clips()
    LIGHT_BG = make_light_bg(0)
    LIGHT_BG_2 = make_light_bg(1)
    DARK_BG = make_dark_bg()
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    noise = np.repeat(np.repeat(noise, 2, axis=0), 2, axis=1)
    g = np.uint8(np.clip(128 + noise * 26, 0, 255))
    GRAIN = Image.fromarray(g, "L").convert("RGBA")
    GRAIN.putalpha(10)
    # vignette (multiply map)
    yy = np.linspace(-1, 1, H)[:, None]
    xx = np.linspace(-1, 1, W)[None, :]
    r = np.sqrt((xx * 0.9) ** 2 + (yy * 0.9) ** 2)
    v = np.clip(1.06 - 0.16 * r ** 2.2, 0, 1)
    VIGNETTE = Image.fromarray(np.uint8(v * 255), "L")


def base_light(t, variant=0):
    bg = (LIGHT_BG if variant == 0 else LIGHT_BG_2).copy()
    return bg


def paste_card(base, frame, box, radius=26, zoom=1.0, pan=(0, 0), alpha=1.0,
               shadow=True, shadow_alpha=120):
    x0, y0, x1, y1 = (int(round(v * S)) for v in box)
    w, h = int(x1 - x0), int(y1 - y0)
    fw, fh = frame.size
    cw, ch = int(fw / zoom), int(fh / zoom)
    cx, cy = fw / 2 + pan[0] * S, fh / 2 + pan[1] * S
    left = int(clamp(cx - cw / 2, 0, fw - cw))
    top = int(clamp(cy - ch / 2, 0, fh - ch))
    crop = frame.crop((left, top, left + cw, top + ch)).resize((w, h), Image.LANCZOS)
    mask = get_mask((w, h), radius * S)
    if shadow:
        sh, pad = get_shadow((w / S, h / S), radius, alpha=shadow_alpha)
        if alpha < 1.0:
            sh = sh.copy()
            sh.putalpha(sh.getchannel("A").point(lambda v: int(v * alpha)))
        base.alpha_composite(sh, (int(x0 - pad * S), int(y0 - pad * S + 18 * S)))
    card = crop.convert("RGBA")
    if alpha < 1.0:
        m = mask.point(lambda v: int(v * alpha))
        card.putalpha(m)
    else:
        card.putalpha(mask)
    base.alpha_composite(card, (int(x0), int(y0)))
    return crop


def draw_wire_cube(base, cx, cy, size, yaw, pitch=0.5, color=(201, 183, 236, 60), width=2):
    pts = []
    for i in range(8):
        x = 1 if i & 1 else -1
        y = 1 if i & 2 else -1
        z = 1 if i & 4 else -1
        x1 = x * math.cos(yaw) - z * math.sin(yaw)
        z1 = x * math.sin(yaw) + z * math.cos(yaw)
        y1 = y * math.cos(pitch) - z1 * math.sin(pitch)
        z2 = y * math.sin(pitch) + z1 * math.cos(pitch)
        f = 3.4 / (3.4 + z2 * 0.6)
        pts.append((cx + x1 * size * f, cy - y1 * size * f))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = SDraw(layer)
    for a in range(8):
        for bit in (1, 2, 4):
            b = a | bit
            if b != a:
                d.line([pts[a], pts[b]], fill=color, width=width)
    base.alpha_composite(layer)


def flash_frame(img, color=(255, 255, 255), alpha=0.0):
    if alpha <= 0:
        return img
    layer = Image.new("RGBA", (W, H), color + (int(255 * clamp(alpha)),))
    img.alpha_composite(layer)
    return img


# ----------------------------------------------------------------- energy fx
HOT = (255, 112, 92)


def speed_streaks(img, p, color=HOT):
    """Radial speed lines bursting outwards from frame centre (cut impact)."""
    if p <= 0:
        return
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = SDraw(layer)
    cx, cy = 960, 540
    for i in range(30):
        ang = i * (2 * math.pi / 30) + 0.21
        ca, sa = math.cos(ang), math.sin(ang)
        r0 = 330 + ((i * 37) % 150)
        ln = (150 + (i * 71) % 300) * (0.35 + 0.65 * p)
        x0, y0 = cx + ca * r0, cy + sa * r0 * 0.72
        x1, y1 = cx + ca * (r0 + ln), cy + sa * (r0 + ln) * 0.72
        a = int(150 * p) if i % 3 else int(90 * p)
        d.line([(x0, y0), (x1, y1)], fill=color + (a,), width=2 + (i % 3))
    img.alpha_composite(layer)


def shockwave(img, p, cx=960, cy=540, color=(255, 236, 246)):
    if p <= 0 or p >= 1:
        return
    r = 90 + 1700 * ease_out(p)
    a = int(150 * (1 - p) ** 1.6)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = SDraw(layer)
    d.ellipse([cx - r, cy - r * 0.62, cx + r, cy + r * 0.62],
              outline=color + (a,), width=max(2, int(10 * (1 - p)) + 2))
    img.alpha_composite(layer)


def chroma_line(img, xy, text, font, fill, tracking, alpha, spread=3, anchor="ma"):
    """Chromatic-split slam text (used sparingly on hero beats)."""
    if alpha <= 0:
        return
    x, y = xy
    paste_text(img, (x - spread, y), text, font, (0, 205, 255), tracking=tracking,
               anchor=anchor, alpha=alpha * 0.20)
    paste_text(img, (x + spread, y), text, font, (255, 40, 150), tracking=tracking,
               anchor=anchor, alpha=alpha * 0.20)
    paste_text(img, (x, y), text, font, fill, tracking=tracking, anchor=anchor, alpha=alpha)


# ----------------------------------------------------------------- scenes
FEATURES = [
    dict(idx="01", kicker="SKETCH", title="草图建模", accent=LAV,
         sub=["画出轮廓，拖一下高度", "平面立刻站起来"],
         chips=["矩形", "圆形", "折线", "多边形"],
         clip="sketch", a=1.5, b=5.35,
         pan_a=(0, 26), pan_b=(0, 0), zoom_a=1.12, zoom_b=1.0),
    dict(idx="02", kicker="BOOLEAN", title="布尔运算", accent=ROSE,
         sub=["合并、相减、相交", "随时改主意也不怕"],
         chips=["合并", "相减", "相交"],
         clip="boolean", a=0.3, b=2.9,
         pan_a=(0, 0), pan_b=(0, 20), zoom_a=1.03, zoom_b=1.0),
    dict(idx="03", kicker="CHAMFER", title="圆角倒角", accent=MINT,
         sub=["一根滑杆", "把生硬的直角变柔和"],
         chips=["圆角", "倒角"],
         clip="fillet", a=1.0, b=4.1,
         pan_a=(0, -20), pan_b=(0, 0), zoom_a=1.02, zoom_b=1.0),
    dict(idx="04", kicker="REVOLVE", title="旋转成型", accent=PEACH,
         sub=["一条轮廓绕轴旋转", "转出完整的三维形体"],
         chips=["旋转", "放样"],
         clip="revolve", a=2.25, b=3.75,
         pan_a=(0, 30), pan_b=(0, 0), zoom_a=1.42, zoom_b=1.02),
    dict(idx="05", kicker="PATTERN", title="阵列复制", accent=LAV,
         sub=["矩形、圆周、镜像", "一次选择铺满场景"],
         chips=["矩形阵列", "圆周阵列", "镜像"],
         clip="pattern", a=0.9, b=3.5,
         pan_a=(0, 0), pan_b=(0, 0), zoom_a=1.04, zoom_b=1.0),
    dict(idx="06", kicker="MATERIAL", title="材质光影", accent=MINT,
         sub=["换一套配色", "再换个光线看看效果"],
         chips=["材质", "阴影", "线框"],
         clip="material", a=0.6, b=5.3,
         pan_a=(0, 0), pan_b=(0, 0), zoom_a=1.02, zoom_b=1.0),
]

SPEED = [
    ("撤销重做", "手滑也不怕", "final", 1.0),
    ("即时保存", "关掉再打开接着做", "final", 3.0),
    ("精确测量", "毫米级尺寸", "sketch", 6.2),
    ("三轴手柄", "拖就完了", "final", 2.0),
    ("阴影光影", "一眼看懂结构", "final", 4.2),
    ("线框模式", "看清每条边", "boolean", 5.0),
    ("矩形阵列", "一次铺满整张桌面", "pattern", 4.0),
    ("布尔切割", "挖孔、开槽、掏空", "boolean", 4.5),
    ("STL 导出", "直接送去打印", "final", 3.8),
    ("Windows", "原生桌面应用", "pattern", 5.0),
    ("macOS", "Apple Silicon 原生", "revolve", 5.5),
    ("Linux", "一条命令跑起来", "hero", 3.0),
]


def scene_intro(img, t):
    d = SDraw(img)
    draw_wire_cube(img, 1290, 360, 330, yaw=t * 0.55 + 0.6, pitch=0.42,
                   color=(201, 183, 236, 46), width=2)
    draw_wire_cube(img, 470, 840, 210, yaw=-t * 0.4, pitch=0.55,
                   color=(201, 183, 236, 34), width=2)

    # opening hairline
    if t < 1.1:
        p = ease_out(span(t, 0.0, 0.5))
        wid = 520 * p
        d.rounded_rectangle([960 - wid / 2, 538, 960 + wid / 2, 541], 2, fill=(201, 183, 236, 200))

    # icon
    ik = span(t, 0.45, 0.9)
    if ik > 0:
        icon = ICON.resize((112 * S, 112 * S), Image.LANCZOS)
        layer = Image.new("RGBA", (140 * S, 140 * S), (0, 0, 0, 0))
        layer.alpha_composite(icon, (14 * S, 14 * S + int((1 - ease_out(ik)) * 26 * S)))
        a = layer.getchannel("A").point(lambda v: int(v * ik))
        layer.putalpha(a)
        img.alpha_composite(layer, (960 * S - 70 * S, 168 * S))

    title = "CUT-MACKER"
    font = F(FONT_LATIN_H, 116)
    track = 7
    total = tracked_width(title, font, track)
    x = 960 - total / 2
    for i, ch in enumerate(title):
        p = ease_out(span(t, 0.55 + i * 0.055, 0.55 + i * 0.055 + 0.34))
        if p <= 0:
            continue
        alpha = p
        dy = (1 - p) * 64
        col = (255, 255, 255) if ch != "-" else LAV_LIGHT
        paste_text(img, (x, 330 + dy), ch, font, col, alpha=alpha)
        x += font.getlength(ch) / S + track

    p = ease_out(span(t, 1.15, 1.6))
    if p > 0:
        paste_text(img, (960, 480 + (1 - p) * 18), "开源免费 · 中文三维设计工作室", F(FONT_CJK_R, 34),
                   (214, 202, 236), tracking=3, anchor="ma", alpha=p)

    p = ease_out(span(t, 2.1, 2.45))
    if p > 0:
        pill_w = 560
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = SDraw(layer)
        ld.rounded_rectangle([960 - pill_w / 2, 560, 960 + pill_w / 2, 620], 30,
                             fill=(255, 255, 255, 18), outline=(201, 183, 236, 110), width=2)
        txt = _fit_text("v0.15.0   ·   Windows / macOS / Linux", F(FONT_CJK_R, 23),
                        (226, 216, 244), 1).convert("RGBA")
        layer.alpha_composite(txt, (int(960 * S - txt.width // 2), 577 * S))
        a = layer.getchannel("A").point(lambda v: int(v * p))
        layer.putalpha(a)
        img.alpha_composite(layer)

    p = ease_out(span(t, 1.6, 2.0))
    if p > 0:
        paste_text(img, (960, 860), "官网  cut-macker.zoogle.ltd", F(FONT_CJK_R, 24),
                   (170, 158, 190), tracking=4, anchor="ma", alpha=p * 0.85)

    # white-out transition
    p = span(t, 3.45, 3.95)
    if p > 0:
        r = 80 + 1500 * ease_in_out(p)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = SDraw(layer)
        ld.ellipse([960 - r, 540 - r, 960 + r, 540 + r], fill=(252, 249, 255, int(255 * p)))
        layer = layer.filter(ImageFilter.GaussianBlur(40))
        img.alpha_composite(layer)


def _fit_text(s, font, color, tracking=0):
    img, _ = text_img(s, font, color + (255,), tracking)
    return img


def scene_hero(img, t, g):
    clip = CLIPMAP["hero"]
    frame = clip.frame(0.4 + t * 1.15)
    pulse = bar_pulse(g)
    card = (70, 40, 1850, 1040)
    z = 1.02 + 0.012 * pulse
    paste_card(img, frame, card, radius=30, zoom=z, shadow=True)

    # top scrim for the slam lines
    scrim = Image.new("RGBA", (W, 420 * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(420 * S):
        a = int(190 * (1 - y / (420 * S)) ** 1.4)
        sd.line([(0, y), (W, y)], fill=(250, 247, 255, a))
    img.alpha_composite(scrim, (0, 0))

    lines = [(0.25, "不需要订阅"), (0.85, "不需要登录"), (1.45, "不需要联网")]
    for k, (delay, text) in enumerate(lines):
        p = span(t, delay, delay + 0.14)
        out = span(t, delay + 0.5, delay + 0.64)
        if p > 0 and out < 1:
            alpha = (1 - out) * ease_out(p)
            dy = (1 - ease_out(p)) * -30 + out * -26
            chroma_line(img, (960, 118 + dy), text, F(FONT_CJK_B, 104), (30, 24, 48),
                        tracking=6, alpha=alpha, spread=3)

    p = ease_out(span(t, 3.5, 3.85))
    if p > 0:
        scale = 0.9 + 0.1 * p
        paste_text(img, (960, 470), "只需要一点想法", F(FONT_CJK_B, 96), (30, 24, 48),
                   tracking=8, anchor="ma", alpha=p)
        paste_text(img, (960, 600), "CUT-MACKER · 三维设计工作台", F(FONT_CJK_R, 26),
                   MUTED, tracking=6, anchor="ma", alpha=p)

    # caption pill bottom-left
    if t < 2.2:
        p = ease_out(span(t, 0.5, 0.85)) * (1 - span(t, 1.9, 2.15))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = SDraw(layer)
        ld.rounded_rectangle([80, 930, 430, 986], 28, fill=(255, 255, 255, 230))
        layer.alpha_composite(_fit_text("● 真机录制 · 无剪辑加速", F(FONT_CJK_R, 22), (74, 65, 96), 1),
                              (104 * S, 948 * S))
        a = layer.getchannel("A").point(lambda v: int(v * p))
        layer.putalpha(a)
        img.alpha_composite(layer)

    img.alpha_composite(flash_over(0.0))


def flash_over(a):
    return Image.new("RGBA", (W, H), (255, 255, 255, int(255 * clamp(a))))


def rail_x(spec_i):
    return 96


def scene_feature(img, t, spec, g):
    tl = t
    accent = spec["accent"]
    clip = CLIPMAP[spec["clip"]]
    card_in = 0.0
    shift = (1 - ease_out(span(tl, 0.0, 0.3))) * 60
    cyc = 1.0 + 0.004 * bar_pulse(g)

    if tl < 2.0:
        frame = clip.frame(spec["a"] + tl)
        zoom, pan = spec["zoom_a"], spec["pan_a"]
        z = zoom * (1.0 + 0.02 * span(tl, 0, 2.0))
    else:
        frame = clip.frame(spec["b"] + (tl - 2.0))
        zoom, pan = spec["zoom_b"], spec["pan_b"]
        z = zoom * (1.06 - 0.05 * span(tl, 2.0, 2.6))
        flash = 1 - span(tl, 2.0, 2.14)
    punch = bar_pulse(g, decay=6.0)
    box = (436 + shift, 150 - 3 * punch, 1850 + shift, 944 - 3 * punch)
    paste_card(img, frame, box, radius=24, zoom=z * cyc, pan=pan, shadow=True)

    if 2.0 <= tl < 2.3:
        a = 1 - span(tl, 2.05, 2.3)
        img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(120 * a))))

    # ---------------- rail
    x = 96
    # big index
    p = ease_out(span(tl, 0.0, 0.3))
    if p > 0:
        paste_text(img, (x - 6, 96 + (1 - p) * 40), spec["idx"], F(FONT_DIN, 176),
                   (123, 95, 181), tracking=2, alpha=0.20 + 0.10 * p)

    # kicker
    p = ease_out(span(tl, 0.12, 0.45))
    if p > 0:
        paste_text(img, (x + 4, 300), spec["kicker"] + " / 0" + spec["idx"][1],
                   F(FONT_LATIN_D, 19), accent, tracking=5, alpha=p)

    # title chars
    font_t = F(FONT_CJK_B, 82)
    ty = 342
    tx = x
    for i, ch in enumerate(spec["title"]):
        p = ease_out(span(tl, 0.15 + i * 0.04, 0.15 + i * 0.04 + 0.34))
        if p > 0:
            paste_text(img, (tx, ty + (1 - p) * 52), ch, font_t, INK + (255,), alpha=p)
        tx += font_t.getlength(ch) / S + 2

    # accent underline sweep
    p = ease_out(span(tl, 0.55, 0.95))
    if p > 0:
        wid = 300 * p
        SDraw(img).rounded_rectangle([x, ty + 108, x + wid, ty + 116], 4,
                                              fill=accent + (235,))

    # subtitle lines
    for i, line in enumerate(spec["sub"]):
        p = ease_out(span(tl, 0.7 + i * 0.1, 1.0 + i * 0.1))
        if p > 0:
            paste_text(img, (x, 500 + i * 46 + (1 - p) * 16), line, F(FONT_CJK_R, 27),
                       INK_SOFT + (255,), tracking=1, alpha=p)

    # chips
    chip_font = F(FONT_CJK_B, 21)
    cx, cy = x, 640
    for i, label in enumerate(spec["chips"]):
        p = ease_out(span(tl, 1.0 + i * 0.16, 1.0 + i * 0.16 + 0.3))
        if p <= 0:
            continue
        tw = tracked_width(label, chip_font, 1)
        w = tw + 44
        h = 46
        if label in ("矩形阵列", "圆周阵列"):
            w = tw + 34
        col = cx
        if cy > 700:
            break
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = SDraw(layer)
        ld.rounded_rectangle([col, cy + (1 - p) * 12, col + w, cy + h + (1 - p) * 12], h / 2,
                             fill=(255, 255, 255, 232), outline=(216, 206, 232, 255), width=1)
        ld.ellipse([col + 15, cy + h / 2 - 3 + (1 - p) * 12, col + 21, cy + h / 2 + 3 + (1 - p) * 12],
                   fill=accent + (255,))
        layer.alpha_composite(_fit_text(label, chip_font, (58, 50, 78), 1).convert("RGBA"),
                              (int((col + 30) * S), int((cy + 11 + (1 - p) * 12) * S)))
        a = layer.getchannel("A").point(lambda v: int(v * p))
        layer.putalpha(a)
        img.alpha_composite(layer)
        cx += w + 12
        if cx > x + 300:
            cx = x
            cy += h + 12

    # section progress
    p = ease_out(span(tl, 0.4, 0.8))
    if p > 0:
        fx = 96
        fy = 900
        SDraw(img).rounded_rectangle([fx, fy, fx + 240, fy + 3], 2, fill=(123, 95, 181, 30))
        idx = FEATURES.index(spec)
        fillw = 240 * ((idx + span(tl, 0, 4.0)) / len(FEATURES))
        SDraw(img).rounded_rectangle([fx, fy, fx + max(4, fillw * p), fy + 3], 2,
                                              fill=(123, 95, 181, 200))
        paste_text(img, (fx + 258, fy - 13), f"{idx + 1} / {len(FEATURES)}", F(FONT_CJK_R, 17),
                   FAINT, tracking=1, alpha=p)


def scene_speed(img, t, item, i, g):
    text, desc, clip_name, t_in = item
    clip = CLIPMAP[clip_name]
    frame = clip.frame(t_in + t * 0.85)
    zoom = 1.045 + 0.02 * (i % 3)
    pan = (((i % 3) - 1) * 40, ((i // 3) % 3 - 1) * 24)
    paste_card(img, frame, (0, 0, W, H), radius=0, zoom=zoom, pan=pan, shadow=False)

    yy = np.linspace(-1, 1, H)[:, None]
    xx = np.linspace(-1, 1, W)[None, :]
    dist = np.sqrt((xx * 0.85) ** 2 + (yy * 0.55) ** 2)
    alpha = 96 + 74 * np.clip(1 - dist / 1.15, 0, 1) ** 1.6
    scrim = np.zeros((H, W, 4), dtype=np.uint8)
    scrim[..., 0] = 15
    scrim[..., 1] = 11
    scrim[..., 2] = 24
    scrim[..., 3] = np.uint8(np.clip(alpha, 0, 255))
    img.alpha_composite(Image.fromarray(scrim, "RGBA"))

    accent = [LAV_LIGHT, MINT, PEACH, ROSE][i % 4]
    paste_text(img, (88, 78), f"{13 + i:02d}", F(FONT_DIN, 66), accent + (240,), tracking=2)
    paste_text(img, (90, 158), "CAPABILITY", F(FONT_LATIN_D, 15), (255, 255, 255, 140), tracking=6)

    p = ease_out(span(t, 0.0, 0.16))
    if p > 0:
        dy = (1 - p) * 44
        # accent bar
        SDraw(img).rounded_rectangle([960 - 40, 384 + dy, 960 + 40, 391 + dy], 3,
                                              fill=accent + (int(255 * p),))
        chroma_line(img, (960, 408 + dy), text, F(FONT_CJK_B, 124), (255, 255, 255),
                    tracking=4, alpha=p, spread=3)
        paste_text(img, (960, 586 + dy), desc, F(FONT_CJK_R, 32), (224, 214, 242), tracking=5,
                   anchor="ma", alpha=p * 0.92)

    # progress dots
    total = len(SPEED)
    span_w = 14
    start_x = 960 - (total * span_w) / 2
    for k in range(total):
        on = k == i
        past = k < i
        col = accent + (255,) if on else ((255, 255, 255, 95) if past else (255, 255, 255, 45))
        rad = 4 if on else 3
        SDraw(img).ellipse([start_x + k * span_w - rad, 940 - rad,
                                     start_x + k * span_w + rad, 940 + rad], fill=col)


def scene_free(img, t, g):
    clip = CLIPMAP["material"]
    frame = clip.frame(1.2 + t * 0.55)
    paste_card(img, frame, (80, 226, 1120, 811), radius=26, zoom=1.02, shadow=True)

    x = 1150
    p = ease_out(span(t, 0.0, 0.35))
    if p > 0:
        paste_text(img, (x, 236 + (1 - p) * 30), "ALL FREE", F(FONT_LATIN_D, 20), LAV + (255,),
                   tracking=7, alpha=p)
    p = ease_out(span(t, 0.05, 0.45))
    if p > 0:
        # highlight block behind 免费
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hd = SDraw(hl)
        hd.rectangle([x + 232, 292, x + 232 + 264, 434], fill=(201, 183, 236, 150))
        a = hl.getchannel("A").point(lambda v: int(v * p * 0.9))
        hl.putalpha(a)
        img.alpha_composite(hl)
        paste_text(img, (x, 286 + (1 - p) * 26), "全部", F(FONT_CJK_B, 116), INK, tracking=4, alpha=p)
        paste_text(img, (x + 236, 286 + (1 - p) * 26), "免费", F(FONT_CJK_B, 116), LAV_DEEP,
                   tracking=4, alpha=p)

    lines = ["没有订阅，没有试用期", "没有广告，也不需要登录"]
    for i, line in enumerate(lines):
        p = ease_out(span(t, 0.32 + i * 0.12, 0.64 + i * 0.12))
        if p > 0:
            paste_text(img, (x, 470 + i * 44 + (1 - p) * 14), line, F(FONT_CJK_R, 28),
                       INK_SOFT, tracking=1, alpha=p)

    chips = ["无订阅", "无广告", "无需登录", "完全离线"]
    for i, label in enumerate(chips):
        p = ease_out(span(t, 0.66 + i * 0.09, 0.66 + i * 0.09 + 0.26))
        if p <= 0:
            continue
        f = F(FONT_CJK_B, 22)
        w = 150
        cx = x + (i % 2) * 168
        cy = 620 + (i // 2) * 58
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = SDraw(layer)
        dy = (1 - p) * 14
        ld.rounded_rectangle([cx, cy + dy, cx + w, cy + 46 + dy], 23, fill=(255, 255, 255, 235),
                             outline=(214, 204, 232, 255), width=1)
        layer.alpha_composite(_fit_text(label, f, (58, 50, 78), 1).convert("RGBA"),
                              (int((cx + (w - tracked_width(label, f, 1)) / 2) * S), int((cy + 11 + dy) * S)))
        a = layer.getchannel("A").point(lambda v: int(v * p))
        layer.putalpha(a)
        img.alpha_composite(layer)

    paste_text(img, (x, 772), "下载即用 · Windows / macOS / Linux", F(FONT_CJK_R, 22), MUTED,
               tracking=2, alpha=ease_out(span(t, 1.7, 2.1)))


def scene_cta(img, t, g):
    draw_wire_cube(img, 1600, 260, 300, yaw=t * 0.35, pitch=0.4, color=(201, 183, 236, 36), width=2)
    draw_wire_cube(img, 300, 860, 220, yaw=-t * 0.3, pitch=0.5, color=(201, 183, 236, 26), width=2)

    p = ease_out(span(t, 0.0, 0.35))
    icon = ICON.resize((92 * S, 92 * S), Image.LANCZOS)
    layer = Image.new("RGBA", (108 * S, 108 * S), (0, 0, 0, 0))
    layer.alpha_composite(icon, (8 * S, 8 * S))
    a = layer.getchannel("A").point(lambda v: int(v * p))
    layer.putalpha(a)
    img.alpha_composite(layer, (960 * S - 54 * S, 116 * S))

    paste_text(img, (960, 246), "CUT-MACKER", F(FONT_LATIN_H, 92), (255, 255, 255), tracking=8,
               anchor="ma", alpha=ease_out(span(t, 0.08, 0.4)))
    paste_text(img, (960, 356), "开源 · 免费 · 跨平台三维设计", F(FONT_CJK_R, 30), (214, 202, 236),
               tracking=6, anchor="ma", alpha=ease_out(span(t, 0.2, 0.5)))

    # three columns
    cols = [
        ("官网", "cut-macker.zoogle.ltd", "下载最新版本"),
        ("GitHub", "peter9130 / cut-macker", "开源，欢迎 star"),
        ("QQ 群", "1016150102", "扫码或搜索群号加入"),
    ]
    base_x = 300
    for i, (head, main, sub) in enumerate(cols):
        p = ease_out(span(t, 0.55 + i * 0.14, 0.55 + i * 0.14 + 0.4))
        if p <= 0:
            continue
        x = base_x + i * 470
        dy = (1 - p) * 26
        if i == 2:
            tile = Image.new("RGBA", (132 * S, 132 * S), (255, 255, 255, 255))
            qr = QR.resize((116 * S, 126 * S), Image.LANCZOS).convert("RGBA")
            tile.alpha_composite(qr, (8 * S, 3 * S))
            tile.putalpha(get_mask((132 * S, 132 * S), 14 * S))
            img.alpha_composite(tile, (int(x * S), int(586 * S + dy * S)))
            tx = x + 150
        else:
            tx = x
        paste_text(img, (tx, 560 + dy), head, F(FONT_CJK_B, 24), LAV_LIGHT, tracking=2, alpha=p)
        paste_text(img, (tx, 602 + dy), main, F(FONT_CJK_R, 32) if i == 0 else F(FONT_LATIN_D, 31),
                   (255, 255, 255), tracking=1, alpha=p)
        paste_text(img, (tx, 652 + dy), sub, F(FONT_CJK_R, 20), (168, 158, 188), tracking=1, alpha=p)

    p = ease_out(span(t, 1.35, 1.7))
    if p > 0:
        paste_text(img, (960, 800), "搜索「Cut-Macker」，或到官网下载", F(FONT_CJK_R, 24),
                   (226, 216, 244), tracking=3, anchor="ma", alpha=p)
        paste_text(img, (960, 866), "v0.15.0  ·  完全本地运行  ·  喜欢的话来个三连", F(FONT_CJK_R, 20),
                   (140, 130, 162), tracking=2, anchor="ma", alpha=p * 0.9)

    fade = span(t, 3.2, 3.95)
    if fade > 0:
        img.alpha_composite(Image.new("RGBA", (W, H), (10, 8, 16, int(255 * fade))))


# ----------------------------------------------------------------- timeline
def render(t):
    g = t
    if t < 4.0:
        img = DARK_BG.copy()
        scene_intro(img, t)
    elif t < 6.0:
        img = LIGHT_BG.copy()
        scene_hero(img, t - 4.0, g)
    elif t < 8.0:
        img = LIGHT_BG_2.copy()
        _scene_hero_tail(img, t - 6.0, g)
    elif t < 32.0:
        idx = int((t - 8.0) // 4.0)
        spec = FEATURES[idx]
        tl = (t - 8.0) - idx * 4.0
        img = (LIGHT_BG if idx % 2 == 0 else LIGHT_BG_2).copy()
        scene_feature(img, tl, spec, g)
    elif t < 44.0:
        idx = int((t - 32.0) // 1.0)
        tl = (t - 32.0) - idx * 1.0
        img = DARK_BG.copy()
        scene_speed(img, tl, SPEED[idx], idx, g)
    elif t < 48.0:
        img = LIGHT_BG.copy()
        scene_free(img, t - 44.0, g)
    else:
        img = DARK_BG.copy()
        scene_cta(img, t - 48.0, g)

    # drop & outro shockwaves
    if 8.0 <= t < 8.55:
        shockwave(img, span(t, 8.0, 8.55))
    if 48.0 <= t < 48.6:
        shockwave(img, span(t, 48.0, 48.6), cy=500)

    # beat-cut flashes at section boundaries
    fl = 0.0
    if 8.0 <= t < 32.0:
        lt = (t - 8.0) % 4.0
        fl = 0.42 * max(0.0, 1 - lt / 0.10)
    elif 32.0 <= t < 44.0:
        lt = (t - 32.0) % 1.0
        fl = 0.26 * max(0.0, 1 - lt / 0.07)
    elif t in (44.0,) or (48.0 <= t < 48.06):
        fl = 0.3
    if fl > 0:
        img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl))))

    # global finishing
    img.alpha_composite(GRAIN)
    img = Image.composite(img.convert("RGB"), Image.new("RGB", (W, H), (0, 0, 0)), VIGNETTE)
    return img


def _scene_hero_tail(img, t, g):
    clip = CLIPMAP["final"]
    frame = clip.frame(0.5 + t * 1.0)
    paste_card(img, frame, (0, 0, W, H), radius=0, zoom=1.0 + 0.02 * t, shadow=False)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for y in range(480 * S):
        a = int(200 * (1 - y / (480 * S)) ** 1.5)
        ld.line([(0, y), (W, y)], fill=(250, 247, 255, a))
    img.alpha_composite(layer)
    p = ease_out(span(t, 0.15, 0.5))
    paste_text(img, (960, 138), "然后，开始建模", F(FONT_CJK_B, 92), INK, tracking=8,
               anchor="ma", alpha=p)


def init():
    global ICON, QR
    init_assets()
    ICON = Image.open(ROOT / "video/assets/icon.png").convert("RGBA")
    QR = Image.open(ROOT / "video/assets/qq-qr.png").convert("RGBA")


def main(argv):
    init()
    FRAMES.mkdir(parents=True, exist_ok=True)
    for old in FRAMES.glob("*.jpg"):
        old.unlink()
    only = argv[1] if len(argv) > 1 else None
    total = int(DURATION * FPS)
    for i in range(total):
        t = i / FPS
        if only:
            times = [float(v) for v in only.split(",")]
            if not any(abs(t - v) < 1.0 / FPS / 2 for v in times):
                continue
        img = render(t)
        img.save(FRAMES / f"{i:05d}.jpg", "JPEG", quality=95, subsampling=1)
        if i % 150 == 0:
            print(f"frame {i}/{total} t={t:.2f}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main(sys.argv)
