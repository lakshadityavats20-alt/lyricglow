import asyncio
import json
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import (QApplication, QComboBox, QFontComboBox, QFormLayout,
                             QMenu, QSlider, QSystemTrayIcon, QWidget)

import overlay as ov

SAVE_FILE = Path.home() / ".lyricglow.json"

# Two colors per theme, as hues from 0 to 1. None = use the album art
THEMES = {
    "Album art": None,
    "Lilac dream": (0.74, 0.86),
    "Ocean": (0.52, 0.62),
    "Sunset": (0.04, 0.93),
    "Forest": (0.33, 0.45),
    "Neon": (0.85, 0.50),
}
STYLES = ["chat", "bubbles", "pop"]

# name: (label, lowest, highest). Sliders use whole numbers
SLIDERS = {
    "FONT_SIZE": ("Text size", 24, 72),
    "DIM": ("Backdrop darkness %", 0, 100),
    "GLOW_WIDTH": ("Glow width", 10, 140),
    "SASS_CHANCE": ("Emoji stickers %", 0, 100),
    "BURST": ("Burst emojis", 0, 40),
}
PERCENT = {"DIM", "SASS_CHANCE"}

settings = {name: round(getattr(ov, name) * (100 if name in PERCENT else 1))
            for name in SLIDERS}
settings.update(theme="Album art", STYLE=ov.STYLE, FONT_NAME=ov.FONT_NAME)
try:
    settings.update(json.loads(SAVE_FILE.read_text()))
except (OSError, ValueError):
    pass                                  # first run: keep the defaults


class ThemedOverlay(ov.Overlay):
    """The same overlay, but a theme can replace the album colors."""

    @property
    def hues(self):
        return THEMES.get(settings["theme"]) or self.album

    @hues.setter
    def hues(self, value):
        self.album = value


def apply(overlay, name, value):
    settings[name] = value
    if name != "theme":
        setattr(ov, name, value / 100 if name in PERCENT else value)
    overlay.glow_key = None               # redraw the glow
    try:
        SAVE_FILE.write_text(json.dumps(settings))
    except OSError:
        pass


class SettingsWindow(QWidget):
    def __init__(self, overlay):
        super().__init__()
        self.setWindowTitle("lyricglow")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumWidth(420)
        self.setStyleSheet("""
            QWidget { background: #1b1724; color: #f1ecff; font-size: 14px; }
            QComboBox, QFontComboBox { background: #2a2438; padding: 6px; border-radius: 6px; }
        """)
        form = QFormLayout(self)
        form.setContentsMargins(24, 24, 24, 24)
        form.setVerticalSpacing(16)

        for name, label, choices in (("theme", "Theme", list(THEMES)),
                                     ("STYLE", "Lyric style", STYLES)):
            box = QComboBox()
            box.addItems(choices)
            box.setCurrentText(settings[name])
            box.currentTextChanged.connect(lambda v, n=name: apply(overlay, n, v))
            form.addRow(label, box)

        font = QFontComboBox()
        font.setCurrentFont(QFont(settings["FONT_NAME"]))
        font.currentFontChanged.connect(
            lambda f: apply(overlay, "FONT_NAME", f.family()))
        form.addRow("Font", font)

        for name, (label, low, high) in SLIDERS.items():
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(low, high)
            slider.setValue(settings[name])
            slider.valueChanged.connect(lambda v, n=name: apply(overlay, n, v))
            form.addRow(label, slider)

    def open(self):
        self.show()
        self.raise_()
        self.activateWindow()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # closing settings keeps lyrics running

    overlay = ThemedOverlay()
    for name in list(settings):
        apply(overlay, name, settings[name])
    overlay.show()
    threading.Thread(target=lambda: asyncio.run(ov.watch_music(overlay)),
                     daemon=True).start()

    window = SettingsWindow(overlay)
    window.open()

    dot = QPixmap(64, 64)
    dot.fill(QColor("#8b5cf6"))
    tray = QSystemTrayIcon(QIcon(dot), app)
    menu = QMenu()
    menu.addAction("Settings", window.open)
    menu.addAction("Quit lyricglow", app.quit)
    tray.setContextMenu(menu)
    tray.show()
    sys.exit(app.exec())
