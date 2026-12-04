"""AI-focused covers (16:9 + B站 16:10) with a strict two-column layout.

Left column: brand, headline, chips (never wider than COL_W).
Right column: the app screenshot, starting at COL_W + gap so type and card can
never touch.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import compose as C
from PIL import Image

C.S = 2
C.init()

OUT = Path("/Volumes/asd/cut-macker/video/out")
FRAME = C.CLIPMAP["ai_param"].frame(5.2)
ICON = Image.open("/Volumes/asd/cut-macker/video/assets/icon.png").convert("RGBA")

X = 92          # left margin
COL_W = 640     # left column width
GAP = 56        # gap between columns


def base_for(w, h):
    bg = C.make_dark_bg()
    bw, bh = bg.size
    tw, th = w * C.S, h * C.S
    if tw > bw:
        bg = bg.resize((tw, th), Image.LANCZOS)
    else:
        x = (bw - tw) // 2
        bg = bg.crop((x, (bh - th) // 2, x + tw, (bh - th) // 2 + th))
    return bg


def brand(img, x, y):
    icon = ICON.resize((92, 92), Image.LANCZOS)
    img.alpha_composite(icon, (int(x * C.S), int(y * C.S)))
    C.paste_text(img, (x + 112, y + 2), "CUT-MACKER", C.F(C.FONT_LATIN_H, 54), (255, 255, 255), tracking=5)
    C.paste_text(img, (x + 114, y + 68), "淡紫色中文 3D 建模工作台",
                 C.F(C.FONT_CJK_R, 25), (196, 186, 218), tracking=2)


def headline(img, y1, y2):
    C.paste_text(img, (X, y1), "让 AI 帮你", C.F(C.FONT_CJK_B, 92), (240, 234, 250), tracking=3)
    C.paste_text(img, (X - 2, y2), "一句话建模", C.F(C.FONT_CJK_B, 120), (214, 194, 255), tracking=3)


def sub_line(img, y):
    C.paste_text(img, (X, y), "MCP · 20 个工具 · DeepSeek 大肥鱼",
                 C.F(C.FONT_CJK_R, 28), (198, 188, 220), tracking=1)


def chips(img, y, max_x=None):
    """Wrap within COL_W so chips never reach the screenshot column."""
    max_x = max_x if max_x is not None else X + COL_W
    cx, cy = X, y
    for label in ("Claude Code", "Codex", "Cursor", "参数化重建"):
        f = C.F(C.FONT_CJK_B, 21)
        tw = C.tracked_width(label, f, 1)
        w = tw + 38
        if cx + w > max_x:
            cx = X
            cy += 58
        d = C.SDraw(img)
        d.rounded_rectangle([cx, cy, cx + w, cy + 48], 24,
                            fill=(58, 44, 88, 210), outline=(168, 148, 210, 120), width=1)
        C.paste_text(img, (cx + 20, cy + 10), label, f, (236, 228, 252), tracking=1)
        cx += w + 14


def url_pill(img, y, w=380):
    d = C.SDraw(img)
    d.rounded_rectangle([X, y, X + w, y + 56], 28, fill=(24, 18, 36, 190))
    C.paste_text(img, (X + 24, y + 16), "cut-macker.zoogle.ltd",
                 C.F(C.FONT_LATIN_D, 26), (255, 255, 255), tracking=2)


def card_box(h):
    left = X + COL_W + GAP
    return left, 0, 1920 - 46, 0


def tagline(img, y, text):
    C.paste_text(img, (X, y), text, C.F(C.FONT_CJK_R, 27), (176, 166, 200), tracking=1)


def cover(w, h, name, headline_y=(250, 352), sub_y=532, chips_y=604, card_y=(250, 940),
          tag_y=None, url_y=None, out_size=None, tag_text=""):
    img = base_for(w, h)
    C.draw_wire_cube(img, 260, h - 120, 230, -0.5, 0.6, (201, 183, 236, 34), 2)
    left = X + COL_W + GAP
    C.paste_card(img, FRAME, (left, card_y[0], 1874, card_y[1]), radius=26, zoom=1.05)
    brand(img, X, 92)
    headline(img, *headline_y)
    sub_line(img, sub_y)
    chips(img, chips_y)
    if tag_y is not None and tag_text:
        tagline(img, tag_y, tag_text)
    if url_y is not None:
        url_pill(img, url_y)
    save(img, *(out_size or (w, h)), name)


def cover_169():
    cover(1920, 1080, "cut-macker-ai-cover-16x9",
          headline_y=(250, 348), sub_y=520, chips_y=592, card_y=(240, 930),
          tag_y=668, tag_text="AI 直接调用建模内核 · 参数化重建 · 导出 STL", url_y=974)


def cover_1610():
    cover(1920, 1200, "cut-macker-ai-cover",
          headline_y=(268, 372), sub_y=548, chips_y=620, card_y=(276, 972),
          tag_y=700, tag_text="AI 直接调用建模内核 · 参数化重建 · 导出 STL",
          url_y=1038, out_size=(1719, 1075))


def save(img, w, h, name):
    out = img.convert("RGB").resize((w, h), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    out.save(OUT / f"{name}.jpg", "JPEG", quality=92)
    out.save(OUT / f"{name}.png", "PNG")
    print("saved", OUT / f"{name}.jpg")


if __name__ == "__main__":
    cover_169()
    cover_1610()
