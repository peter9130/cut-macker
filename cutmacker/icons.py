"""Embedded line-icon set.

All icons are authored as 24x24 SVG paths so they stay crisp on every
platform without bundling image files.
"""

from __future__ import annotations

from functools import lru_cache

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

_ICON_BODIES: dict[str, str] = {
    "undo": '<path d="M9.5 14.5 5 10l4.5-4.5"/><path d="M5 10h9.2A5.8 5.8 0 0 1 20 15.8v.7"/>',
    "redo": '<path d="M14.5 14.5 19 10l-4.5-4.5"/><path d="M19 10h-9.2A5.8 5.8 0 0 0 4 15.8v.7"/>',
    "select": '<path d="M6 3.4 18.7 10l-5.2 1.9L10.4 17 6 3.4Z" fill="$C" fill-opacity="0.12"/>',
    "box": '<path d="m12 2.8 8.4 4.6v9.2L12 21.2 3.6 16.6V7.4L12 2.8Z"/><path d="m3.6 7.4 8.4 4.6 8.4-4.6M12 12v9.2"/>',
    "cylinder": '<ellipse cx="12" cy="6.2" rx="7.4" ry="3.2"/><path d="M4.6 6.2v11.6c0 1.8 3.3 3.2 7.4 3.2s7.4-1.4 7.4-3.2V6.2"/><path d="M4.6 12c0 1.8 3.3 3.2 7.4 3.2s7.4-1.4 7.4-3.2" opacity=".42"/>',
    "sphere": '<circle cx="12" cy="12" r="8.7"/><ellipse cx="12" cy="12" rx="4" ry="8.7" opacity=".45"/><path d="M3.6 9.1h16.8" opacity=".45"/>',
    "cone": '<path d="M12 3 4.6 18.1h14.8L12 3Z"/><ellipse cx="12" cy="18.1" rx="7.4" ry="2.5"/><path d="M12 3v15.1" opacity=".4"/>',
    "torus": '<ellipse cx="12" cy="12" rx="9" ry="5.8"/><ellipse cx="12" cy="12" rx="4.2" ry="2.3" opacity=".65"/><path d="M4.8 7.2c1 2.2 3.8 3.8 7.2 3.8s6.2-1.6 7.2-3.8" opacity=".3"/>',
    "pyramid": '<path d="m12 2.8 8.6 15.4L12 21.2 3.4 18.2 12 2.8Z"/><path d="m3.4 18.2 8.6-4.4 8.6 4.4M12 2.8v11"/>',
    "pull": '<path d="M4.5 20h15"/><path d="M12 16.2V4.2"/><path d="m7.9 8.6 4.1-4.4 4.1 4.4"/><path d="M7.4 16.2h9.2" opacity=".35"/>',
    "fillet": '<path d="M4 20V9.2A5.2 5.2 0 0 1 9.2 4H20"/><path d="M4 13.4h4.6A4.8 4.8 0 0 0 13.4 8.6V4" opacity=".36"/><path d="M15.8 20H20"/>',
    "chamfer": '<path d="M8 3.5h8l4.5 4.5v8L16 20.5H8L3.5 16V8L8 3.5Z"/><path d="M3.5 8H8V3.5M16 3.5V8h4.5M20.5 16H16v4.5M8 20.5V16H3.5" opacity=".55"/>',
    "split": '<path d="M4 20 20 4" stroke-dasharray="2.8 2.4"/><path d="m4 5 6.5 4.5L4 14V5ZM20 10l-6.5 4.5L20 19V10Z" fill="$C" fill-opacity=".13"/>',
    "revolve": '<path d="M20 9.2A8.3 8.3 0 1 0 20.5 14"/><path d="M20.6 4.6v5.1h-5.1"/><path d="M12 4v16" stroke-dasharray="2.4 2.2" opacity=".65"/>',
    "loft": '<path d="M4 18h16M6 14h12M8 10h8M10 6h4" opacity=".8"/><path d="M4 18 6 14l2-4 2-4h4l2 4 2 4 2 4"/>',
    "shell": '<path d="M4 4.2h16v15.6H4z"/><path d="M8.2 8.4h7.6v7.2H8.2z" opacity=".65"/><path d="M4 8.4h4.2M15.8 8.4H20M4 15.6h4.2M15.8 15.6H20" opacity=".4"/>',
    "move": '<path d="M12 3v18M3 12h18"/><path d="m9.2 5.8 2.8-3 2.8 3M9.2 18.2l2.8 3 2.8-3M5.8 9.2l-3 2.8 3 2.8M18.2 9.2l3 2.8-3 2.8"/>',
    "rotate": '<path d="M19.3 9.5A8.3 8.3 0 1 0 20.3 14"/><path d="M20.6 4.7v5.1h-5.1"/>',
    "scale": '<path d="M14 3.6h6.4v6.4"/><path d="m20 4-7.8 7.8"/><path d="M10 20.4H3.6V14"/><path d="m4 20 7.8-7.8"/><path d="M4 10V4h6M14 20h6v-6" opacity=".35"/>',
    "combine": '<circle cx="9.2" cy="9.2" r="5.2"/><circle cx="14.8" cy="14.8" r="5.2"/><path d="M11.3 11.3c1.7-1.7 1.7 1.7 0 0Z" fill="$C"/>',
    "copy": '<rect x="8.6" y="8.6" width="11.2" height="11.2" rx="2.4"/><path d="M15.4 5.4V4.8A2.2 2.2 0 0 0 13.2 2.6H4.8A2.2 2.2 0 0 0 2.6 4.8v8.4a2.2 2.2 0 0 0 2.2 2.2h.6"/>',
    "text": '<path d="M4.2 6.4V4h15.6v2.4M12 4v16M8.4 20h7.2"/>',
    "measure": '<path d="M3.2 16.8 16.8 3.2l4 4L7.2 20.8l-4-4Z"/><path d="m7 13 2 2M10 10l2 2M13 7l2 2"/>',
    "material": '<path d="M12 3.2a8.8 8.8 0 1 0 0 17.6c1.6 0 2.2-1.1 1.6-2.5-.6-1.5.2-2.6 1.7-2.6h2.2a3 3 0 0 0 3-3A8.9 8.9 0 0 0 12 3.2Z"/><circle cx="7.7" cy="10.2" r="1" fill="$C"/><circle cx="11.1" cy="7.2" r="1" fill="$C"/><circle cx="15.2" cy="8.1" r="1" fill="$C"/>',
    "pan": '<path d="M12 3.5v17M3.5 12h17"/><path d="m9.4 6.1 2.6-2.6 2.6 2.6M9.4 17.9l2.6 2.6 2.6-2.6M6.1 9.4l-2.6 2.6 2.6 2.6M17.9 9.4l2.6 2.6-2.6 2.6"/>',
    "orbit": '<circle cx="12" cy="12" r="4.7"/><ellipse cx="12" cy="12" rx="9.2" ry="4" transform="rotate(-28 12 12)"/><circle cx="19.4" cy="8.3" r="1.5" fill="$C" stroke="none"/>',
    "zoom": '<circle cx="10.8" cy="10.8" r="6.7"/><path d="m15.8 15.8 4.6 4.6M8.2 10.8h5.2M10.8 8.2v5.2"/>',
    "fit": '<path d="M9 4H4v5M15 4h5v5M9 20H4v-5M15 20h5v-5"/><rect x="9.1" y="9.1" width="5.8" height="5.8" rx="1" opacity=".65"/>',
    "display": '<circle cx="12" cy="12" r="8.8"/><path d="M12 3.2a8.8 8.8 0 0 1 0 17.6Z" fill="$C" fill-opacity=".38"/><path d="M12 3.2a8.8 8.8 0 0 1 0 17.6" opacity=".8"/>',
    "wireframe": '<path d="m12 2.8 8.4 4.6v9.2L12 21.2 3.6 16.6V7.4L12 2.8Z"/><path d="m3.6 7.4 8.4 4.6 8.4-4.6M12 12v9.2" opacity=".55"/><path d="M7.8 5.1 16.2 19M16.2 5.1 7.8 19" opacity=".3"/>',
    "visibility": '<path d="M2.5 12s3.6-6.8 9.5-6.8 9.5 6.8 9.5 6.8-3.6 6.8-9.5 6.8S2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="2.7"/><path d="m4.8 4.8 14.4 14.4" opacity=".0"/>',
    "eye": '<path d="M2.5 12s3.6-6.8 9.5-6.8 9.5 6.8 9.5 6.8-3.6 6.8-9.5 6.8S2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="2.7"/>',
    "eye_off": '<path d="M4 4.7 20 19.3"/><path d="M9.7 5.6A10 10 0 0 1 12 5.2c5.9 0 9.5 6.8 9.5 6.8a17 17 0 0 1-2.3 3.1M6.5 7.5A17.3 17.3 0 0 0 2.5 12s3.6 6.8 9.5 6.8a10 10 0 0 0 4.2-.9"/><path d="M10 10.2a2.7 2.7 0 0 0 3.7 3.7"/>',
    "grid": '<rect x="3.4" y="3.4" width="17.2" height="17.2" rx="2"/><path d="M9.1 3.4v17.2M14.9 3.4v17.2M3.4 9.1h17.2M3.4 14.9h17.2" opacity=".55"/>',
    "snap": '<path d="M6.2 4.5v6.3a5.8 5.8 0 0 0 11.6 0V4.5"/><path d="M9.9 4.5v6.1a2.1 2.1 0 0 0 4.2 0V4.5"/><path d="M6.2 4.5h3.7M14.1 4.5h3.7" opacity=".6"/><path d="M12 16.6v4.1" opacity="0"/>',
    "search": '<circle cx="10.8" cy="10.8" r="6.8"/><path d="m15.8 15.8 4.5 4.5"/>',
    "trash": '<path d="M4 6.8h16M9 3.8h6M6.1 6.8l.9 13a1.8 1.8 0 0 0 1.8 1.7h6.4a1.8 1.8 0 0 0 1.8-1.7l.9-13M10 10.5v7M14 10.5v7"/>',
    "duplicate": '<rect x="8.8" y="8.8" width="11.4" height="11.4" rx="2.2"/><path d="M15.2 5.5V4.9A2.3 2.3 0 0 0 12.9 2.6H4.9A2.3 2.3 0 0 0 2.6 4.9v8a2.3 2.3 0 0 0 2.3 2.3h.6"/><path d="M14.5 11.4v6.2M11.4 14.5h6.2" opacity=".8"/>',
    "lock": '<rect x="4.8" y="10.2" width="14.4" height="10.6" rx="2.4"/><path d="M8.3 10.2V7.6a3.7 3.7 0 0 1 7.4 0v2.6"/>',
    "plus": '<path d="M12 4.5v15M4.5 12h15"/>',
    "chevron_down": '<path d="m6.5 9.2 5.5 5.5 5.5-5.5"/>',
    "chevron_right": '<path d="m9.2 6.5 5.5 5.5-5.5 5.5"/>',
    "chevron_up": '<path d="m6.5 14.8 5.5-5.5 5.5 5.5"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "minimize": '<path d="M5 12h14"/>',
    "maximize": '<rect x="5" y="5" width="14" height="14" rx="1.4"/>',
    "restore": '<path d="M8.4 8.4V6a1.6 1.6 0 0 1 1.6-1.6h8A1.6 1.6 0 0 1 19.6 6v8a1.6 1.6 0 0 1-1.6 1.6h-2.4"/><rect x="4.4" y="8.4" width="11.2" height="11.2" rx="1.6"/>',
    "help": '<circle cx="12" cy="12" r="8.8"/><path d="M9.6 9.3a2.5 2.5 0 1 1 3.3 2.4c-.7.3-.9.8-.9 1.5v.3"/><circle cx="12" cy="16.8" r=".9" fill="$C" stroke="none"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 6.8"/>',
    "folder": '<path d="M3.4 6.7A2.2 2.2 0 0 1 5.6 4.5h4l2 2.4h6.8a2.2 2.2 0 0 1 2.2 2.2v8.7a2.2 2.2 0 0 1-2.2 2.2H5.6a2.2 2.2 0 0 1-2.2-2.2V6.7Z"/>',
    "save": '<path d="M4.5 4.5h11.6l3.4 3.4v11.6H4.5V4.5Z"/><path d="M8 4.5v5.4h7V4.5M8 19.5v-6h8v6"/>',
    "export": '<path d="M12 15.2V3.8M7.7 8.1 12 3.8l4.3 4.3"/><path d="M4.5 14.2v4.8a1.7 1.7 0 0 0 1.7 1.7h11.6a1.7 1.7 0 0 0 1.7-1.7v-4.8"/>',
    "home": '<path d="m3.6 11.3 8.4-7.5 8.4 7.5"/><path d="M5.7 9.8v9.7h12.6V9.8"/><path d="M9.7 19.5v-5.4h4.6v5.4"/>',
    "layers": '<path d="m12 3.4 9 4.4-9 4.4-9-4.4 9-4.4Z"/><path d="m3.8 12.2 8.2 4 8.2-4M3.8 16.4l8.2 4 8.2-4" opacity=".65"/>',
    "cube": '<path d="m12 2.8 8.4 4.6v9.2L12 21.2 3.6 16.6V7.4L12 2.8Z"/><path d="m3.6 7.4 8.4 4.6 8.4-4.6M12 12v9.2"/>',
    "perspective": '<path d="M3.5 19.5 8 4.5h8l4.5 15H3.5Z"/><path d="M8 4.5h8M3.5 19.5h17" opacity=".35"/>',
    "ortho": '<rect x="4" y="6" width="16" height="12" rx="1.5"/><path d="M8 6v3M16 15v3M4 12h3M17 12h3" opacity=".5"/>',
    "pin": '<path d="M9.4 3.8h5.2l-.8 5.1 3.2 3.2H6.9l3.3-3.2-.8-5.1Z"/><path d="M12 12.1v8"/>',
    "more": '<circle cx="5.2" cy="12" r="1.4" fill="$C" stroke="none"/><circle cx="12" cy="12" r="1.4" fill="$C" stroke="none"/><circle cx="18.8" cy="12" r="1.4" fill="$C" stroke="none"/>',
    "dots": '<circle cx="12" cy="5.3" r="1.4" fill="$C" stroke="none"/><circle cx="12" cy="12" r="1.4" fill="$C" stroke="none"/><circle cx="12" cy="18.7" r="1.4" fill="$C" stroke="none"/>',
    "cloud": '<path d="M7.2 18.3h10a4 4 0 0 0 .7-7.9 5.8 5.8 0 0 0-11.2-1.2 4.6 4.6 0 0 0 .5 9.1Z"/>',
    "sparkle": '<path d="M12 2.8c.6 4.6 2.6 6.6 7.2 7.2-4.6.6-6.6 2.6-7.2 7.2-.6-4.6-2.6-6.6-7.2-7.2 4.6-.6 6.6-2.6 7.2-7.2Z"/>',
    "sun": '<circle cx="12" cy="12" r="3.6"/><path d="M12 2.8v2M12 19.2v2M2.8 12h2M19.2 12h2M5.5 5.5l1.4 1.4M17.1 17.1l1.4 1.4M18.5 5.5l-1.4 1.4M6.9 17.1l-1.4 1.4"/>',
    "reset": '<path d="M4.2 8.4A8.6 8.6 0 1 1 4 14.6"/><path d="M4.2 3.9v4.8h4.8"/>',
    "clipboard": '<rect x="5" y="4.6" width="14" height="16" rx="2.2"/><path d="M8.7 4.6V3.2h6.6v1.4M8.6 10.2h6.8M8.6 14h6.8M8.6 17.8h4.2"/>',
    "sketch": '<path d="m4.5 19.5 1.1-4.5L16.4 4.2a2.1 2.1 0 0 1 3 3L8.6 18.0l-4.1 1.5Z"/><path d="m14.5 6.1 3 3M4.6 19.4l3.1-.8"/>',
    "rect2d": '<rect x="4.2" y="6" width="15.6" height="12" rx=".5"/><path d="M4.2 9.4h1.2M18.6 9.4h1.2M4.2 14.6h1.2M18.6 14.6h1.2" opacity=".55"/>',
    "circle2d": '<circle cx="12" cy="12" r="8.4"/><path d="M12 12h5.5" opacity=".45"/><circle cx="12" cy="12" r="1" fill="$C" stroke="none"/>',
    "polyline": '<path d="m3.8 17.6 4.4-9 5.1 5.2 6.9-8.7"/><circle cx="3.8" cy="17.6" r="1.3" fill="$C" stroke="none"/><circle cx="8.2" cy="8.6" r="1.3" fill="$C" stroke="none"/><circle cx="13.3" cy="13.8" r="1.3" fill="$C" stroke="none"/><circle cx="20.2" cy="5.1" r="1.3" fill="$C" stroke="none"/>',
    "polygon2d": '<path d="m12 3.3 7.5 4.3v8.8L12 20.7l-7.5-4.3V7.6L12 3.3Z"/><circle cx="12" cy="12" r="1.2" fill="$C" stroke="none"/>',
    "hole": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.3"/><path d="M12 3.8v2.6M12 17.6v2.6" opacity=".45"/>',
    "sweep": '<path d="M3.8 18c3.2-9.4 13.2-9.4 16.4 0" stroke-dasharray="2.6 2.4"/><circle cx="4.6" cy="18" r="2"/><circle cx="19.4" cy="18" r="2" opacity=".5"/><path d="M12 9.2V3.6M9.7 5.9 12 3.6l2.3 2.3" opacity=".8"/>',
    "pattern": '<rect x="3.8" y="3.8" width="5.4" height="5.4" rx=".8"/><rect x="14.8" y="3.8" width="5.4" height="5.4" rx=".8"/><rect x="3.8" y="14.8" width="5.4" height="5.4" rx=".8"/><rect x="14.8" y="14.8" width="5.4" height="5.4" rx=".8" opacity=".55"/>',
    "align": '<path d="M4 3.5v17"/><rect x="7.6" y="6.8" width="11.8" height="4.2" rx=".8"/><rect x="7.6" y="13.6" width="7.4" height="4.2" rx=".8" opacity=".55"/>',
    "user": '<circle cx="12" cy="8.2" r="3.5"/><path d="M4.8 20a7.2 7.2 0 0 1 14.4 0"/>',
}


@lru_cache(maxsize=512)
def _renderer(name: str, color: str) -> QSvgRenderer:
    body = _ICON_BODIES.get(name)
    if body is None:
        body = _ICON_BODIES["cube"]
    body = body.replace("$C", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.65" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    return QSvgRenderer(svg.encode("utf-8"))


def draw_icon(painter: QPainter, name: str, color: str | QColor, rect: QRectF | None = None) -> None:
    color_str = color.name() if isinstance(color, QColor) else color
    renderer = _renderer(name, color_str)
    if rect is None:
        rect = QRectF(0, 0, 24, 24)
    renderer.render(painter, rect)


@lru_cache(maxsize=256)
def make_icon(name: str, color: str = "#5A5270", size: int = 20) -> QIcon:
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_icon(painter, name, color, QRectF(0, 0, size * 2, size * 2))
    painter.end()
    pix.setDevicePixelRatio(2.0)
    return QIcon(pix)
