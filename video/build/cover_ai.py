"""AI-focused covers for the MCP promo (16:9 + B站 16:10)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import compose as C
from PIL import Image, ImageDraw

C.S = 2
C.init()

OUT = Path("/Volumes/asd/cut-macker/video/out")
FRAME = C.CLIPMAP["ai_param"].frame(5.2)


def base_for(w, h):
    bg = C.make_dark_bg()
    bw, bh = bg.size
    target_w, target_h = w * C.S, h * C.S
    if target_w > bw:
        bg = bg.resize((target_w, target_h), Image.LANCZOS)
    else:
        x = (bw - target_w) // 2
        bg = bg.crop((x, (bh - target_h) // 2, x + target_w, (bh - target_h) // 2 + target_h))
    return bg


def brand(img, x, y):
    icon = C.ICON if hasattr(C, "ICON") else None
    icon = Image.open("/Volumes/asd/cut-macker/video/assets/icon.png").convert("RGBA")
    icon = icon.resize((92, 92), Image.LANCZOS)
    img.alpha_composite(icon, (int(x * C.S), int(y * C.S)))
    C.paste_text(img, (x + 112, y + 2), "CUT-MACKER", C.F(C.FONT_LATIN_H, 54), (255, 255, 255), tracking=5)
    C.paste_text(img, (x + 114, y + 68), "淡紫色中文 3D 建模工作台", C.F(C.FONT_CJK_R, 25), (196, 186, 218), tracking=2)


def chips(img, x, y, labels, max_x=None):
    cx, cy = x, y
    for label in labels:
        f = C.F(C.FONT_CJK_B, 22)
        tw = C.tracked_width(label, f, 1)
        w = tw + 38
        if max_x is not None and cx + w > max_x:
            cx = x
            cy += 60
        d = C.SDraw(img)
        d.rounded_rectangle([cx, cy, cx + w, cy + 50], 25, fill=(58, 44, 88, 210), outline=(168, 148, 210, 120), width=1)
        C.paste_text(img, (cx + 22, cy + 11), label, f, (236, 228, 252), tracking=1)
        cx += w + 14


def cover_169():
    w, h = 1920, 1080
    img = base_for(w, h)
    C.draw_wire_cube(img, 260, 980, 230, -0.5, 0.6, (201, 183, 236, 34), 2)
    C.paste_card(img, FRAME, (700, 276, 1866, 934), radius=26, zoom=1.05)
    brand(img, 92, 92)
    C.paste_text(img, (92, 250), "让 AI 帮你", C.F(C.FONT_CJK_B, 96), (240, 234, 250), tracking=3)
    C.paste_text(img, (88, 360), "一句话建模", C.F(C.FONT_CJK_B, 132), (214, 194, 255), tracking=3)
    C.paste_text(img, (92, 536), "MCP · 20 个工具 · DeepSeek 大肥鱼", C.F(C.FONT_CJK_R, 30), (198, 188, 220), tracking=1)
    chips(img, 92, 606, ["Claude Code", "Codex", "Cursor", "参数化重建"], max_x=736)
    d = C.SDraw(img)
    d.rounded_rectangle([92, 1002, 470, 1058], 28, fill=(24, 18, 36, 190))
    C.paste_text(img, (116, 1018), "cut-macker.zoogle.ltd", C.F(C.FONT_LATIN_D, 26), (255, 255, 255), tracking=2)
    save(img, 1920, 1080, "cut-macker-ai-cover-16x9")


def cover_1610():
    w, h = 1920, 1200
    img = base_for(w, h)
    C.draw_wire_cube(img, 1560, 220, 300, 0.7, 0.45, (201, 183, 236, 40), 2)
    C.paste_card(img, FRAME, (700, 300, 1836, 939), radius=28, zoom=1.05)
    brand(img, 92, 104)
    C.paste_text(img, (92, 268), "让 AI 帮你", C.F(C.FONT_CJK_B, 96), (240, 234, 250), tracking=3)
    C.paste_text(img, (88, 386), "一句话建模", C.F(C.FONT_CJK_B, 132), (214, 194, 255), tracking=3)
    C.paste_text(img, (92, 560), "MCP · 20 个工具 · DeepSeek 大肥鱼", C.F(C.FONT_CJK_R, 30), (198, 188, 220), tracking=1)
    chips(img, 92, 630, ["Claude Code", "Codex", "Cursor", "参数化重建"], max_x=760)
    save(img, 1719, 1075, "cut-macker-ai-cover")


def save(img, w, h, name):
    out = img.convert("RGB").resize((w, h), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    out.save(OUT / f"{name}.jpg", "JPEG", quality=92)
    out.save(OUT / f"{name}.png", "PNG")
    print("saved", OUT / f"{name}.jpg")


if __name__ == "__main__":
    cover_169()
    cover_1610()
