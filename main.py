#!/usr/bin/env python3
"""
Desktop Companion 2D Animated Avatar
A desktop pet written in Python using PyQt6.
Roams along your screen, reacts to clicks, follows your cursor with its eyes,
sleeps, talks, and responds to physics dragging and dropping.
"""

import os
import sys
import signal
import argparse

# On Linux (Wayland / X11), pure Wayland forbids client windows from setting their own coordinates.
# Setting QT_QPA_PLATFORM=xcb uses XWayland, allowing the avatar to roam freely across the desktop.
if sys.platform.startswith("linux") and "QT_QPA_PLATFORM" not in os.environ and os.environ.get("DISPLAY"):
    os.environ["QT_QPA_PLATFORM"] = "xcb"

from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PyQt6.QtCore import QTimer, Qt, qInstallMessageHandler, QtMsgType
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPolygonF, QBrush, QPen
from PyQt6.QtCore import QPointF

from avatar_window import AvatarWindow


def qt_message_filter(mode, context, message):
    """Suppress font bearing calculations and internal warning spam."""
    if "minimum bearings" in message or "bearings for" in message:
        return
    if mode in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
        print(f"[Qt] {message}", file=sys.stderr)


def parse_args():
    parser = argparse.ArgumentParser(description="2D Animated Desktop Avatar in Python")
    parser.add_argument(
        "--size",
        type=int,
        default=160,
        help="Size of the avatar window in pixels (default: 160)"
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=70.0,
        help="Walking speed in pixels/second (default: 70.0)"
    )
    parser.add_argument(
        "--theme",
        type=str,
        default="orange",
        choices=["orange", "lavender", "sakura", "midnight", "snow"],
        help="Fur color theme (default: orange)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable detailed debug event logging"
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="Show the avatar on the desktop immediately on startup (default: start in top bar)"
    )
    return parser.parse_args()


def create_tray_icon() -> QIcon:
    """Draw a cute mini cat-face icon for the top bar / system tray."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    fur = QColor("#f4a261")
    ear_inner = QColor("#f28482")
    outline = QColor("#2b2d42")

    painter.setPen(QPen(outline, 3))
    painter.setBrush(QBrush(fur))

    # Left & right ears
    painter.drawPolygon(QPolygonF([QPointF(12, 26), QPointF(14, 6), QPointF(28, 18)]))
    painter.drawPolygon(QPolygonF([QPointF(52, 26), QPointF(50, 6), QPointF(36, 18)]))

    # Inner ears
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(ear_inner))
    painter.drawPolygon(QPolygonF([QPointF(15, 22), QPointF(16, 11), QPointF(24, 18)]))
    painter.drawPolygon(QPolygonF([QPointF(49, 22), QPointF(48, 11), QPointF(40, 18)]))

    # Head
    painter.setPen(QPen(outline, 3))
    painter.setBrush(QBrush(fur))
    painter.drawEllipse(10, 16, 44, 40)

    # Eyes
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(outline))
    painter.drawEllipse(21, 31, 6, 7)
    painter.drawEllipse(37, 31, 6, 7)

    # Nose
    painter.setBrush(QBrush(ear_inner))
    painter.drawPolygon(QPolygonF([QPointF(30, 41), QPointF(34, 41), QPointF(32, 44)]))

    painter.end()
    return QIcon(pixmap)


def main():
    args = parse_args()
    from logger import set_debug, is_debug, debug_log
    set_debug(args.debug)
    if is_debug():
        debug_log("SYSTEM", "=== DEBUG MODE ENABLED ===")
        debug_log("CONFIG", f"Options: size={args.size}, speed={args.speed}, theme={args.theme}, debug={args.debug}")

    # Suppress font bearing warnings
    qInstallMessageHandler(qt_message_filter)

    # Ensure clean terminal exit on Ctrl+C
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    app = QApplication(sys.argv)
    app.setApplicationName("DesktopAvatar")

    # IMPORTANT: Keep the avatar running when the scheduling dialog or any secondary window is closed
    app.setQuitOnLastWindowClosed(False)

    # Periodic timer to allow Python's signal handler to process Ctrl+C
    sig_timer = QTimer()
    sig_timer.start(300)
    sig_timer.timeout.connect(lambda: None)

    window = AvatarWindow(size=args.size)
    window.behavior.walk_speed = args.speed
    if args.theme != "orange":
        window.set_color_theme(args.theme)

    def toggle_avatar():
        if window.isVisible():
            window.hide()
        else:
            window.show()
            window.raise_()

    # System tray / top bar icon
    tray = QSystemTrayIcon(create_tray_icon(), app)
    tray.setToolTip("Desktop Avatar (Click to show/hide)")

    tray_menu = QMenu()
    act_toggle = tray_menu.addAction("🐾 Show Avatar")
    act_toggle.triggered.connect(toggle_avatar)

    act_sched = tray_menu.addAction("📅 Work & Reminder Scheduler...")
    act_sched.triggered.connect(window.open_schedule_dialog)

    tray_menu.addSeparator()
    act_quit = tray_menu.addAction("❌ Quit Avatar")
    act_quit.triggered.connect(app.quit)

    def update_tray_menu():
        act_toggle.setText("🙈 Hide Avatar" if window.isVisible() else "🐾 Show Avatar")

    tray_menu.aboutToShow.connect(update_tray_menu)
    tray.setContextMenu(tray_menu)

    def on_tray_activated(reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            toggle_avatar()

    tray.activated.connect(on_tray_activated)
    tray.show()

    if args.show:
        window.show()

    print("=" * 60)
    print("🐾 2D Desktop Avatar is now running!")
    print("=" * 60)
    print("• Left-Click: Pet the avatar (happy animation & hearts)")
    print("• Left-Click & Drag: Pick up and move anywhere on your screen")
    print("• Release in Air: Watch gravity drop and bounce on the floor!")
    print("• Right-Click: Open menu for colors, speed, actions, and exit")
    print("• Press Ctrl+C in this terminal to quit")
    print("=" * 60)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
