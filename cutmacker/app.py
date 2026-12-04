"""Application entry point and headless screenshot helper."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QFont, QFontMetrics, QPainter, QPalette, QPixmap
from PyQt6.QtWidgets import QApplication

from . import theme
from .geometry import Scene, build_sample_scene
from .window import MainWindow


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Cut-Macker · lavender 3D design studio")
    parser.add_argument("--open", dest="open_path", help="Open a .cutm project")
    parser.add_argument("--empty", action="store_true", help="Start with an empty canvas")
    parser.add_argument("--screenshot", help="Render a PNG and exit")
    parser.add_argument("--size", default="1600x1000", help="Screenshot size, e.g. 1600x1000")
    parser.add_argument("--select", dest="select_name", help="Select an object by name before capture")
    parser.add_argument("--tab", choices=["scene", "library", "materials"], default="scene")
    parser.add_argument("--tool", choices=["select", "move", "rotate", "scale"], default="select")
    parser.add_argument("--delay", type=int, default=900, help="Capture delay in milliseconds")
    parser.add_argument("--ui-scale", dest="ui_scale", type=float, default=None, help="Override automatic UI scale (0.85-1.22)")
    parser.add_argument("--mcp", action="store_true", help="Run the stdio MCP server instead of the GUI")
    return parser.parse_args(argv)


def build_application(argv: list[str] | None = None) -> tuple[QApplication, MainWindow, argparse.Namespace]:
    args = parse_args(argv)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Cut-Macker")
    app.setOrganizationName("CutMacker")
    app.setApplicationDisplayName("Cut-Macker 三维设计")
    app.setStyle("Fusion")

    if args.ui_scale:
        scale = args.ui_scale
    elif args.screenshot:
        try:
            scale = theme.scale_for_height(int(args.size.lower().split("x", 1)[1]))
        except Exception:
            scale = 1.0
    else:
        screen = app.primaryScreen()
        scale = theme.scale_for_height(screen.availableGeometry().height() if screen else 1000)
    theme.set_ui_scale(scale)
    app.setFont(theme.font(12))
    # Warm the CJK font cache once so the first window paint never shows
    # placeholder glyphs while macOS loads PingFang.
    _warmup = QPixmap(320, 32)
    _warmup.fill(Qt.GlobalColor.transparent)
    _painter = QPainter(_warmup)
    _painter.setFont(theme.font(12))
    _painter.drawText(0, 22, "薰衣草多肉 中文界面")
    _painter.end()
    QFontMetrics(theme.font(12)).horizontalAdvance("中文")
    app.setStyleSheet(theme.app_qss())
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, theme.qcolor(theme.BG))
    palette.setColor(QPalette.ColorRole.Base, theme.qcolor(theme.SURFACE))
    palette.setColor(QPalette.ColorRole.Text, theme.qcolor(theme.TEXT))
    palette.setColor(QPalette.ColorRole.WindowText, theme.qcolor(theme.TEXT))
    app.setPalette(palette)

    scene = None
    path = None
    if args.open_path:
        scene = Scene.open(args.open_path)
        path = args.open_path
    elif args.empty:
        scene = Scene()
    else:
        scene = build_sample_scene()

    window = MainWindow(initial_scene=scene, initial_path=path)
    if args.screenshot:
        width, height = (int(v) for v in args.size.lower().split("x", 1))
        window.resize(width, height)
    return app, window, args


def run(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--mcp" in argv:
        # Headless: never create a QApplication, so this works over SSH/CI.
        from .mcp import main as mcp_main

        return mcp_main([a for a in argv if a != "--mcp"])
    app, window, args = build_application(argv)
    window.show()

    if args.screenshot:
        def capture() -> None:
            # Optional presentation state for documentation captures.
            if args.select_name:
                for obj in window.scene.objects:
                    if obj.name.lower() == args.select_name.lower():
                        window.viewport.select_object_by_id(obj.id, False)
                        break
            if args.tool != "select":
                window.viewport.set_transform_tool(args.tool)
            if args.tab == "library":
                window.sidebar._switch_tab(1)
            elif args.tab == "materials":
                window.sidebar._switch_tab(2)
            QApplication.processEvents()
            path = Path(args.screenshot).expanduser().resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            pixmap = window.grab()
            if not pixmap.save(str(path), "PNG"):
                print(f"Could not save screenshot to {path}", file=sys.stderr)
                app.exit(1)
                return
            print(path)
            app.quit()

        QTimer.singleShot(max(200, args.delay), capture)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
