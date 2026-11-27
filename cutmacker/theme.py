"""Cut-Macker visual language: a soft lavender take on 123D Design."""

from __future__ import annotations

from PyQt6.QtGui import QColor, QFont, QFontDatabase

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

BG = "#F1EEF6"
BG_DEEP = "#E9E4F0"
SURFACE = "#FCFBFD"
SURFACE_2 = "#F5F2F9"
SURFACE_3 = "#EAE5F1"
WHITE = "#FFFFFF"
BORDER = "#DED7E9"
BORDER_STRONG = "#C9C0D8"
TEXT = "#2A2531"
TEXT_SOFT = "#514B5C"
MUTED = "#7D7589"
FAINT = "#A79FB2"
ACCENT = "#7B5FB5"
ACCENT_STRONG = "#5F4595"
ACCENT_DARK = "#4B3578"
ACCENT_SOFT = "#EEE9F6"
ACCENT_SOFT_2 = "#F6F2FB"
ACCENT_LINE = "#C8B8DF"
MINT = "#74A995"
PEACH = "#D89B86"
ROSE = "#C97896"

VIEW_BG_TOP = "#F8F6FB"
VIEW_BG_BOTTOM = "#F1EDF6"
GRID_MINOR = "#DDD6E6"
GRID_MAJOR = "#CCC0DC"
GRID_AXIS_X = "#C99AAB"
GRID_AXIS_Z = "#8FAF9F"
SELECT = "#6C4FA8"
SHADOW = "#8E80A0"

CHIP_BG = "#FCFBFD"
CHIP_BORDER = "#DAD2E6"

UI_FONT_CANDIDATES = [
    "PingFang SC",
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "Source Han Sans SC",
    "Noto Sans CJK SC",
    "Noto Sans SC",
    "WenQuanYi Micro Hei",
    "Avenir Next",
    "Segoe UI",
    "Helvetica Neue",
    "Arial",
]

BRAND_FONT_CANDIDATES = ["Avenir Next", "Inter", "Segoe UI", "Helvetica Neue", "Arial"]

MONO_FONT_CANDIDATES = ["SF Mono", "JetBrains Mono", "Menlo", "Consolas", "DejaVu Sans Mono"]


def pick_font(candidates: list[str]) -> str:
    available = set(QFontDatabase.families())
    for family in candidates:
        if family in available:
            return family
    return "Sans Serif"


_UI_FAMILY: str | None = None
_MONO_FAMILY: str | None = None
_BRAND_FAMILY: str | None = None
_UI_SCALE = 1.0


def set_ui_scale(scale: float) -> None:
    global _UI_SCALE
    _UI_SCALE = max(0.85, min(1.22, float(scale)))


def scale_for_height(height: int) -> float:
    """Resolution-aware UI scale, kept within a desktop-safe range."""
    if height >= 1600:
        return 1.22
    if height >= 1280:
        return 1.16
    if height >= 950:
        return 1.10
    if height >= 780:
        return 1.02
    return 0.92


def ui_scale() -> float:
    return _UI_SCALE


def px(value: float) -> int:
    return max(1, int(round(value * _UI_SCALE)))


def fs(value: float) -> str:
    return f"{max(1.0, value * _UI_SCALE):.1f}px"


def ui_family() -> str:
    global _UI_FAMILY
    if _UI_FAMILY is None:
        _UI_FAMILY = pick_font(UI_FONT_CANDIDATES)
    return _UI_FAMILY


def brand_family() -> str:
    global _BRAND_FAMILY
    if _BRAND_FAMILY is None:
        _BRAND_FAMILY = pick_font(BRAND_FONT_CANDIDATES)
    return _BRAND_FAMILY


def mono_family() -> str:
    global _MONO_FAMILY
    if _MONO_FAMILY is None:
        _MONO_FAMILY = pick_font(MONO_FONT_CANDIDATES)
    return _MONO_FAMILY


def font(
    size: float = 12,
    weight: QFont.Weight = QFont.Weight.Normal,
    *,
    letter_spacing: float = 0.0,
    family: str | None = None,
) -> QFont:
    scaled = max(6.5, float(size) * _UI_SCALE)
    f = QFont(family or ui_family())
    f.setPointSizeF(scaled)
    f.setWeight(weight)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    if letter_spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, letter_spacing)
    return f


def qcolor(value: str, alpha: int | None = None) -> QColor:
    c = QColor(value)
    if alpha is not None:
        c.setAlpha(alpha)
    return c


def app_qss() -> str:
    return f"""
* {{
    font-family: "{ui_family()}";
    color: {TEXT};
    outline: none;
}}
QWidget {{
    background: transparent;
}}
QLabel {{
    background: transparent;
}}
QToolTip {{
    background: {TEXT};
    color: #FFFFFF;
    border: none;
    border-radius: 7px;
    padding: 6px 9px;
    font-size: {fs(12)};
}}
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 26px 7px 12px;
    border-radius: 5px;
    font-size: {fs(12.5)};
}}
QMenu::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT_DARK};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 6px 8px;
}}
QLineEdit {{
    background: {SURFACE_2};
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 6px 9px;
    selection-background-color: {ACCENT};
    selection-color: white;
}}
QLineEdit:focus {{
    background: {WHITE};
    border: 1px solid {ACCENT_LINE};
}}
QDoubleSpinBox {{
    background: {SURFACE_2};
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 4px 7px;
    font-size: {fs(11)};
    color: {TEXT};
}}
QDoubleSpinBox:focus {{
    background: white;
    border: 1px solid {ACCENT_LINE};
}}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    width: 0px;
    border: none;
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea QWidget {{
    background: transparent;
}}
QLabel {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 2px 1px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_STRONG};
    border-radius: 3px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {ACCENT_LINE};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QFileDialog {{
    background: {SURFACE};
}}
QMessageBox {{
    background: {SURFACE};
}}
"""
