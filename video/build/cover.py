"""Render Cut-Macker covers in 16:9, 4:3 and 16:10 from one design system.

Layouts are authored in design units (1920x1080 / 1440x1080) and rendered at
2x through compose.py helpers, then downsampled for crisp type.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import compose as C
from PIL import Image, ImageDraw

C.S = 2
C.init()

OUT = Path("/Volumes/asd/cut-macker/video/out")
FRAME = C.CLIPMAP["material"].frame(5.6)


def base_for(w, h):
    bg = C.make_light_bg(0)
    bw, bh = bg.size
    target_w, target_h = w * C.S, h * C.S
    if target_w > bw:
        bg = bg.resize((target_w, target_h), Image.LANCZOS)
    else:
        x = (bw - target_w) // 2
        bg = bg.crop((x, (bh - target_h) // 2, x + target_w, (bh - target_h) // 2 + target_h))
    return bg


def chip_row(img, x, y, labels, accent=C.LAV, font_size=23, height=48, gap=12, max_x=None):
    cx = x
    for label in labels:
        f = C.F(C.FONT_CJK_B, font_size)
        tw = C.tracked_width(label, f, 1)
        w = tw + 40
        if max_x is not None and cx + w > max_x:
            cx = x
            y += height + gap
        d = C.SDraw(img)
        d.rounded_rectangle([cx, y, cx + w, y + height], height / 2,
                            fill=(255, 255, 255, 238), outline=(210, 198, 232, 255), width=1)
        C.paste_text(img, (cx + 20, y + (height - font_size) / 2 - 1), label, f, (58, 50, 78), tracking=1)
        cx += w + gap
    return cx


def brand(img, x, y, icon_size=92, word=54, sub=True):
    icon = C.ICON.resize((icon_size * C.S, icon_size * C.S), Image.LANCZOS)
    img.alpha_composite(icon, (x * C.S, y * C.S))
    C.paste_text(img, (x + icon_size + 20, y + 2), "CUT-MACKER", C.F(C.FONT_LATIN_H, word),
                 C.INK, tracking=3)
    if sub:
        C.paste_text(img, (x + icon_size + 22, y + word + 10), "v0.15.0  ·  开源免费",
                     C.F(C.FONT_CJK_R, 22), C.MUTED, tracking=2)


def ribbon(img, w, h, height=94, pad=84):
    d = C.SDraw(img)
    d.rectangle([0, h - height, w, h], fill=(75, 53, 120, 255))
    C.paste_text(img, (pad, h - height + (height - 34) / 2 - 2), "cut-macker.zoogle.ltd",
                 C.F(C.FONT_LATIN_D, 32), (255, 255, 255), tracking=2)
    C.paste_text(img, (w - pad, h - height + (height - 28) / 2 - 2), "GitHub  peter9130 / cut-macker",
                 C.F(C.FONT_CJK_R, 24), (201, 183, 236), tracking=2, anchor="ra")


def save(img, w, h, name):
    out = img.convert("RGB").resize((w, h), Image.LANCZOS)
    out.save(OUT / f"{name}.png", optimize=True)
    out.save(OUT / f"{name}.jpg", quality=92, optimize=True)
    print(name, out.size)


# ------------------------------------------------------------------ 16:9
def cover_169():
    w, h = 1920, 1080
    img = base_for(w, h)
    C.draw_wire_cube(img, 260, 980, 230, -0.5, 0.6, (123, 95, 181, 30), 2)
    C.paste_card(img, FRAME, (668, 292, 1858, 961), radius=26, zoom=1.04, shadow=True)
    brand(img, 92, 92)
    C.paste_text(img, (92, 250), "免费开源的", C.F(C.FONT_CJK_B, 92), C.INK, tracking=2)
    C.paste_text(img, (88, 360), "三维建模", C.F(C.FONT_CJK_B, 128), C.LAV_DEEP, tracking=2)
    C.paste_text(img, (92, 528), "画草图 → 拉伸 → 倒角 → 导出 STL",
                 C.F(C.FONT_CJK_R, 30), C.INK_SOFT, tracking=1)
    chip_row(img, 92, 610, ["无需登录", "完全离线", "Win / macOS / Linux", "4K · 60FPS"], max_x=620)
    ribbon(img, w, h)
    save(img, 1920, 1080, "cut-macker-cover-16x9")


# ------------------------------------------------------------------ 4:3
def cover_43():
    w, h = 1440, 1080
    img = base_for(w, h)
    C.paste_card(img, FRAME, (120, 404, 1320, 1079), radius=24, zoom=1.02, shadow=True)
    brand(img, 64, 52, icon_size=72, word=42)
    C.paste_text(img, (64, 158), "免费开源的", C.F(C.FONT_CJK_B, 66), C.INK, tracking=1)
    C.paste_text(img, (60, 232), "三维建模", C.F(C.FONT_CJK_B, 104), C.LAV_DEEP, tracking=1)
    C.paste_text(img, (66, 360), "画草图 → 拉伸 → 倒角 → 导出 STL",
                 C.F(C.FONT_CJK_R, 25), C.INK_SOFT, tracking=1)
    # badge on the card
    f = C.F(C.FONT_CJK_B, 21)
    label = "4K · 60FPS"
    tw = C.tracked_width(label, f, 1)
    d = C.SDraw(img)
    bx, by = 120 + 1200 - 150 - 20, 404 + 20
    d.rounded_rectangle([bx, by, bx + tw + 34, by + 44], 22, fill=(30, 24, 48, 190))
    C.paste_text(img, (bx + 17, by + 9), label, f, (255, 255, 255), tracking=1)
    # url pill bottom-left over the card
    d2 = C.SDraw(img)
    d2.rounded_rectangle([120, 1000, 512, 1058], 29, fill=(24, 18, 36, 170))
    C.paste_text(img, (146, 1018), "cut-macker.zoogle.ltd", C.F(C.FONT_LATIN_D, 26),
                 (255, 255, 255), tracking=2)
    save(img, 1440, 1080, "cut-macker-cover-4x3")


# ------------------------------------------------------------------ 16:10 (B站默认)
def cover_1610():
    w, h = 1920, 1200
    img = base_for(w, h)
    C.draw_wire_cube(img, 1560, 220, 300, 0.7, 0.45, (123, 95, 181, 40), 2)
    C.draw_wire_cube(img, 260, 980, 240, -0.5, 0.6, (123, 95, 181, 30), 2)
    C.paste_card(img, FRAME, (700, 300, 1836, 939), radius=28, zoom=1.04, pan=(0, 0))
    brand(img, 92, 104, icon_size=96, word=58)
    C.paste_text(img, (92, 268), "免费开源的", C.F(C.FONT_CJK_B, 92), C.INK, tracking=2)
    C.paste_text(img, (88, 386), "三维建模", C.F(C.FONT_CJK_B, 128), C.LAV_DEEP, tracking=2)
    C.paste_text(img, (92, 540), "画草图 → 拉伸 → 倒角 → 导出 STL",
                 C.F(C.FONT_CJK_R, 30), C.INK_SOFT, tracking=1)
    chip_row(img, 92, 640, ["无需登录", "完全离线", "Win / macOS / Linux", "4K · 60FPS"], max_x=660)
    ribbon(img, w, h)
    save(img, 1719, 1075, "cut-macker-cover")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    cover_169()
    cover_43()
    cover_1610()
