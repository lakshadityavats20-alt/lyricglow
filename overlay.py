import asyncio
import math
import random
import re
import signal
import sys
import threading
import time
from datetime import datetime, timezone

import requests
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPixmap, QImage, QColor, QPainterPath, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen, QBrush
from PyQt6.QtWidgets import QApplication, QWidget
from winrt.windows.storage.streams import Buffer, InputStreamOptions
from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
)

# Change these to style your app
STYLE = "chat"           # "pop", "bubbles" or "chat"
GAP = 30                 # space between bubbles
SASS = ["💅", "✨", "🔥", "😩", "🫶", "👀", "💀", "😮‍💨", "🥺", "💖"]
SASS_CHANCE = 0.45       # 0 = no random emojis, 1 = on every bubble
HYPE_ARTIST = "justin bieber"     # this artist gets extra sass
HYPE = ["💜", "✨", "🔥", "😍", "🎤", "🫶", "💅", "🧢"]
BURST = 18               # emojis that explode out on each new hype line
DIM = 0.72               # chat backdrop: 0 = clear desktop, 1 = solid
CHAT_COLOR = ""          # "" = album color, or a code like "#0A84FF" for blue
GLOW_WIDTH = 60          # how far the light spreads, in pixels
FONT_NAME = "Segoe UI"
FONT_SIZE = 40
START_HUE = 0.72         # 0 = red, 0.33 = green, 0.66 = blue, 0.8 = purple


# Words that get a little icon. Add your own!
ICONS = {
    "wait": "⏳", "minute": "🕘", "time": "⏰", "heart": "❤️", "love": "❤️",
    "night": "🌙", "moon": "🌙", "star": "⭐", "stars": "⭐", "fire": "🔥",
    "rain": "🌧️", "sun": "☀️", "sky": "☁️", "drive": "🚗", "road": "🛣️",
    "dance": "💃", "cry": "😢", "eyes": "👀", "money": "💸", "home": "🏠",
}
# Small words that should never be the big one
SMALL = {"the", "and", "you", "your", "that", "this", "with", "for", "but",
         "i'm", "it's", "don't", "just", "when", "what"}


def clean(word):
    return word.lower().strip(".,!?\'\"()")


def get_lyrics(title, artist):
    try:
        response = requests.get(
            "https://lrclib.net/api/search",
            params={"track_name": title, "artist_name": artist},
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException:
        return []

    for result in response.json():
        if result.get("syncedLyrics"):
            lines = []
            for row in result["syncedLyrics"].splitlines():
                match = re.match(r"\[(\d+):(\d+\.\d+)\](.*)", row)
                if match:
                    seconds = int(match[1]) * 60 + float(match[2])
                    lines.append((seconds, match[3].strip()))
            return lines
    return []


async def album_hues(info):
    """Pick the two strongest colors from the album art."""
    try:
        stream = await info.thumbnail.open_read_async()
        buffer = Buffer(stream.size)
        await stream.read_async(buffer, stream.size, InputStreamOptions.READ_AHEAD)
        image = QImage.fromData(bytes(memoryview(buffer))[:buffer.length])
        if image.isNull():
            return None
        image = image.scaled(32, 32)
        scores = [0.0] * 12               # the color wheel cut into 12 slices
        for x in range(32):
            for y in range(32):
                c = image.pixelColor(x, y)
                if c.hsvHueF() >= 0:      # greys have no hue
                    scores[int(c.hsvHueF() * 12) % 12] += c.hsvSaturationF() * c.valueF()
        best = sorted(range(12), key=lambda n: scores[n], reverse=True)
        second = best[1] if scores[best[1]] > 0 else (best[0] + 2) % 12
        return ((best[0] + 0.5) / 12, (second + 0.5) / 12)
    except Exception as error:
        print("Couldn't read album art:", error)
        return None


def get_position(session, playing):
    timeline = session.get_timeline_properties()
    position = timeline.position.total_seconds()
    if playing:
        elapsed = datetime.now(timezone.utc) - timeline.last_updated_time
        position += elapsed.total_seconds()
    return position


class Overlay(QWidget):
    def __init__(self):
        super().__init__()
        self.line = "Play a song"
        self.started = time.monotonic()   # when the current line began
        self.duration = 2.0               # how long it lasts, in seconds
        self.playing = False
        self.glow_key, self.glow = None, None
        self.emojis = {}                  # emoji pictures, drawn once
        self.hype = False                 # True while HYPE_ARTIST is playing
        self.hues = (START_HUE, (START_HUE + 0.2) % 1)
        self.history = []                 # recent lines, for bubbles
        self.lines = []                   # all lyric lines, for chat
        self.index = -1                   # which one is being sung
        self.positions = {}               # where each bubble is right now

        # No border, always on top, see-through, and clicks pass through
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(QApplication.primaryScreen().geometry())

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)   # redraw about 30 times a second
        self.timer.start(16)
        self.last_frame = time.monotonic()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if STYLE == "chat":
            self.draw_backdrop(painter)
        self.draw_glow(painter)
        if self.hype and self.playing:
            self.draw_floaters(painter)
        if STYLE == "chat":
            self.draw_chat(painter)
        elif STYLE == "bubbles":
            self.draw_bubbles(painter)
        else:
            self.draw_lyric(painter)
        if self.hype and self.playing:
            self.draw_burst(painter)

    def draw_bubbles(self, painter):
        if self.line and (not self.history or self.history[-1] != self.line):
            self.history = (self.history + [self.line])[-4:]
        font = QFont(FONT_NAME, int(FONT_SIZE * 0.55), QFont.Weight.DemiBold)
        metrics = QFontMetricsF(font)
        painter.setFont(font)
        p = min(1, (time.monotonic() - self.started) / 0.3)
        y = self.height() * 0.82 + (1 - p) * 30          # slides up
        for age, text in enumerate(reversed(self.history)):
            box = metrics.boundingRect(QRectF(0, 0, self.width() * 0.35, 500),
                                       Qt.TextFlag.TextWordWrap, text)
            w, h = box.width() + 44, box.height() + 24
            y -= h
            bubble = QRectF(self.width() * 0.94 - w, y, w, h)
            painter.setOpacity((p if age == 0 else 1) * (1 - age * 0.22))
            painter.setPen(Qt.PenStyle.NoPen)
            if age == 0:
                fill = QLinearGradient(bubble.topLeft(), bubble.bottomRight())
                fill.setColorAt(0, QColor.fromHsvF(self.hues[0], 0.75, 0.85))
                fill.setColorAt(1, QColor.fromHsvF(self.hues[1], 0.75, 0.85))
                painter.setBrush(QBrush(fill))
            else:
                painter.setBrush(QColor(25, 25, 30, 225))
            painter.drawRoundedRect(bubble, 22, 22)
            painter.setPen(QColor("white"))
            painter.drawText(bubble.adjusted(22, 12, -22, -12), Qt.TextFlag.TextWordWrap, text)
            y -= 10

    def draw_backdrop(self, painter):
        shade = QLinearGradient(0, 0, self.width(), self.height())
        shade.setColorAt(0, QColor.fromHsvF(self.hues[1], 0.7, 0.10))
        shade.setColorAt(1, QColor.fromHsvF(self.hues[0], 0.7, 0.32))
        painter.setOpacity(DIM if self.playing else DIM * 0.6)
        painter.fillRect(self.rect(), QBrush(shade))

    def draw_chat(self, painter):
        now = self.index
        if now < 0:                       # before the first line
            messages = [(-1, self.line)] if self.line else []
        else:
            messages = [(n, self.lines[n]) for n in range(max(0, now - 4), min(len(self.lines), now + 1))
                        if self.lines[n]]
        font = QFont(FONT_NAME, int(FONT_SIZE * 0.65), QFont.Weight.DemiBold)
        metrics = QFontMetricsF(font)
        painter.setFont(font)

        sizes = []
        for _, text in messages:
            box = metrics.boundingRect(QRectF(0, 0, self.width() * 0.38, 600),
                                       Qt.TextFlag.TextWordWrap, text)
            sizes.append((box.width() + 52, box.height() + 28))

        # Keep the current line's bottom edge a bit below the middle
        now_time = time.monotonic()
        ease = 1 - math.exp(-9 * min(0.1, now_time - self.last_frame))
        self.last_frame = now_time
        done_count = sum(1 for n, _ in messages if n <= now)
        y = self.height() * 0.72 - sum(h + GAP for _, h in sizes[:done_count])

        positions = {}
        for (n, text), (w, h) in zip(messages, sizes):
            # glide from the old position toward the new one
            old = self.positions.get(n, y + 80)
            top = old + (y - old) * ease
            positions[n] = top
            y += h + GAP

            done = n <= now
            current = n == now
            mine = sum(1 for t in self.lines[:n + 1] if t) % 2 == 1   # True = right side
            left = self.width() * 0.75 - w if mine else self.width() * 0.25
            bubble = QRectF(left, top, w, h)
            color = (QColor(CHAT_COLOR) if CHAT_COLOR and mine
                     else QColor.fromHsvF(self.hues[0 if mine else 1], 0.8, 0.95))
            anchor = bubble.right() if mine else bubble.left()

            painter.save()
            if current:
                p = min(1, (now_time - self.started) / 0.55)
                k = 6 if self.hype else 3
                pop = 1 + (k + 1) * (p - 1) ** 3 + k * (p - 1) ** 2   # overshoot
                painter.translate(anchor, bubble.bottom())
                painter.scale(0.55 + 0.45 * pop, 0.55 + 0.45 * pop)
                painter.translate(-anchor, -bubble.bottom())

            painter.setOpacity(1 if current else max(0.25, 1 - abs(now - n) * 0.22))
            painter.setPen(Qt.PenStyle.NoPen)
            if current:                                  # soft halo
                halo = QColor(color)
                halo.setAlpha(16)
                painter.setBrush(halo)
                for spread in range(4, 26, 4):
                    painter.drawRoundedRect(bubble.adjusted(-spread, -spread, spread, spread),
                                            26 + spread, 26 + spread)
            if done:
                fill = QLinearGradient(bubble.topLeft(), bubble.bottomRight())
                fill.setColorAt(0, color.lighter(118))
                fill.setColorAt(1, color.darker(125))
                painter.setBrush(QBrush(fill))
            else:
                painter.setBrush(QColor(255, 255, 255, 30))     # frosted look
            painter.drawRoundedRect(bubble, 26, 26)
            if current:
                tail = QPainterPath()
                out = 1 if mine else -1
                tail.moveTo(anchor - 28 * out, bubble.bottom() - 2)
                tail.quadTo(anchor - 6 * out, bubble.bottom() + 2,
                            anchor + 6 * out, bubble.bottom() + 11)
                tail.quadTo(anchor - 2 * out, bubble.bottom() - 4,
                            anchor - 4 * out, bubble.bottom() - 20)
                painter.setBrush(color.darker(125))
                painter.drawPath(tail)
            painter.setPen(QColor("white"))
            painter.drawText(bubble.adjusted(26, 14, -26, -14), Qt.TextFlag.TextWordWrap, text)

            dice = random.Random(f"{n}{text}")
            if self.hype or dice.random() < SASS_CHANCE:
                icon = next((ICONS[clean(w)] for w in text.split() if clean(w) in ICONS),
                            dice.choice(SASS))
                corner = bubble.left() if mine else bubble.right()
                painter.translate(corner, bubble.top())
                painter.rotate(dice.uniform(-20, 20))
                self.emoji(painter, icon, 0, 0, FONT_SIZE * 0.7)
                painter.setFont(font)
                if self.hype:
                    painter.resetTransform()
                    painter.translate(bubble.right() if mine else bubble.left(), bubble.bottom())
                    painter.rotate(dice.uniform(-25, 25))
                    self.emoji(painter, dice.choice(HYPE), 0, 0, FONT_SIZE * 0.6)
                    painter.setFont(font)
            painter.restore()
        self.positions = positions

    def emoji(self, painter, icon, x, y, size):
        if icon not in self.emojis:
            picture = QPixmap(128, 128)
            picture.fill(Qt.GlobalColor.transparent)
            brush = QPainter(picture)
            font = QFont("Segoe UI Emoji")
            font.setPixelSize(96)
            brush.setFont(font)
            brush.setPen(QColor("white"))
            brush.drawText(picture.rect(), Qt.AlignmentFlag.AlignCenter, icon)
            brush.end()
            self.emojis[icon] = picture
        side = size * 1.8
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(QRectF(x - side / 2, y - side / 2, side, side),
                           self.emojis[icon], QRectF(0, 0, 128, 128))

    def draw_floaters(self, painter):
        painter.setOpacity(0.85)
        painter.setPen(QColor("white"))
        now = time.monotonic()
        for i in range(28):
            progress = (now * (0.07 + i % 4 * 0.015) + i * 0.137) % 1   # 0 bottom, 1 top
            column = 0.03 + (i % 8) * 0.022
            if i % 2:
                column = 1 - column                                     # right side
            x = self.width() * column + math.sin(now * 2 + i) * 18
            y = self.height() * (1.05 - progress * 1.15)
            size = 26 + int(12 * max(0, math.sin(now * 6 + i)))
            self.emoji(painter, HYPE[i % len(HYPE)], x, y, size)

    def draw_burst(self, painter):
        t = (time.monotonic() - self.started) / 0.9       # lasts 0.9 seconds
        if not 0 <= t < 1:
            return
        dice = random.Random(f"{self.index}{self.line}")
        out = 1 - (1 - t) ** 3                            # fast, then slows
        painter.save()
        painter.setOpacity(1 - t ** 2)
        painter.setPen(QColor("white"))
        for i in range(BURST):
            angle = math.tau * i / BURST + dice.uniform(-0.2, 0.2)
            reach = dice.uniform(0.18, 0.4) * self.width()
            x = self.width() / 2 + math.cos(angle) * reach * out
            y = self.height() * 0.66 + math.sin(angle) * reach * out * 0.7
            size = dice.randint(24, 46)
            self.emoji(painter, dice.choice(HYPE), x, y, size)
        painter.restore()

    def draw_glow(self, painter):
        now = time.monotonic()
        breath = 0.75 + 0.25 * math.sin(now * 1.5)         # gentle pulse
        if not self.playing:
            breath = 0.3

        ratio = self.devicePixelRatioF()
        key = (self.hues, self.width(), self.height())
        if key != self.glow_key:
            self.glow_key = key
            self.glow = QPixmap(int(self.width() * ratio), int(self.height() * ratio))
            self.glow.setDevicePixelRatio(ratio)
            self.glow.fill(Qt.GlobalColor.transparent)
            gradient = QLinearGradient(0, 0, self.width(), self.height())
            gradient.setColorAt(0, QColor.fromHsvF(self.hues[0], 0.8, 1.0))
            gradient.setColorAt(1, QColor.fromHsvF(self.hues[1], 0.8, 1.0))
            brush = QPainter(self.glow)
            for inset in range(0, GLOW_WIDTH, 2):
                brush.setOpacity((1 - inset / GLOW_WIDTH) ** 2)
                brush.setPen(QPen(QBrush(gradient), 2))
                brush.drawRect(QRectF(self.rect()).adjusted(
                    inset + 1, inset + 1, -inset - 1, -inset - 1))
            brush.end()

        # Only paint the four edges, not the empty middle
        w, h, g = self.width(), self.height(), GLOW_WIDTH
        painter.setOpacity(breath)
        for x, y, width, height in ((0, 0, w, g), (0, h - g, w, g),
                                    (0, g, g, h - 2 * g), (w - g, g, g, h - 2 * g)):
            painter.drawPixmap(QRectF(x, y, width, height), self.glow,
                               QRectF(x * ratio, y * ratio, width * ratio, height * ratio))

    def draw_lyric(self, painter):
        words = self.line.split()
        if not words:
            return

        # The longest meaningful word becomes the big one
        big = max(range(len(words)), key=lambda i: (
            clean(words[i]) not in SMALL, len(clean(words[i]))))

        # Stack the words: the big one alone, others up to two per row
        rows = []
        for i in range(len(words)):
            if i != big and rows and len(rows[-1]) < 2 and big not in rows[-1]:
                rows[-1].append(i)
            else:
                rows.append([i])

        # Estimate when each word is sung: longer words take longer
        weights = [len(w) + 2 for w in words]
        singing = min(self.duration * 0.85, len(words) * 0.55)
        starts = [singing * sum(weights[:i]) / sum(weights) for i in range(len(words))]
        age = time.monotonic() - self.started
        current = max((i for i in range(len(words)) if starts[i] <= age), default=0)

        labels = [f"{w} {ICONS[clean(w)]}" if clean(w) in ICONS else w for w in words]
        fonts = [QFont(FONT_NAME, int(FONT_SIZE * (2.2 if i == big else 1.2)),
                       QFont.Weight.Black) for i in range(len(words))]
        metrics = [QFontMetricsF(f) for f in fonts]
        widths = [m.horizontalAdvance(t) for m, t in zip(metrics, labels)]
        gap = FONT_SIZE * 0.5

        heights = [max(metrics[i].height() for i in row) for row in rows]
        total = sum(heights)
        widest = max(sum(widths[i] for i in row) + gap * (len(row) - 1) for row in rows)
        shrink = min(1, self.height() * 0.7 / total, self.width() * 0.8 / widest)

        painter.save()
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(shrink, shrink)
        accent = QColor.fromHsvF(self.hues[0], 0.45, 1.0)

        y = -total / 2
        for number, (row, height) in enumerate(zip(rows, heights)):
            x = -(sum(widths[i] for i in row) + gap * (len(row) - 1)) / 2
            for i in row:
                if age >= starts[i]:
                    p = min(1, (age - starts[i]) / 0.25)
                    pop = 1 + 2.7 * (p - 1) ** 3 + 1.7 * (p - 1) ** 2   # overshoot, then settle
                    painter.save()
                    painter.translate(x + widths[i] / 2, y + height / 2)
                    painter.rotate((-3, 2, -1, 3)[number % 4])
                    painter.scale(0.5 + 0.5 * pop, 0.5 + 0.5 * pop)
                    painter.setOpacity(p)
                    painter.setFont(fonts[i])
                    box = QRectF(-widths[i], -height / 2, widths[i] * 2, height)
                    painter.setPen(QColor(0, 0, 0, 180))
                    painter.drawText(box.translated(3, 4), Qt.AlignmentFlag.AlignCenter, labels[i])
                    painter.setPen(accent if i == current else QColor("white"))
                    painter.drawText(box, Qt.AlignmentFlag.AlignCenter, labels[i])
                    painter.restore()
                x += widths[i] + gap
            y += height
        painter.restore()


async def watch_music(overlay):
    manager = await MediaManager.request_async()
    current_song = None
    lyrics = []
    art_due = None

    while True:
        session = manager.get_current_session()
        if session:
            info = await session.try_get_media_properties_async()
            song = (info.title, info.artist)
            overlay.hype = HYPE_ARTIST in f"{info.artist} {info.title}".lower()
            overlay.playing = session.get_playback_info().playback_status == Status.PLAYING

            if song != current_song:
                current_song = song
                overlay.line = info.title
                overlay.started = time.monotonic()
                overlay.duration = 2.0
                lyrics = get_lyrics(*song)
                overlay.history = []
                overlay.lines, overlay.index, overlay.positions = [], -1, {}
                art_due = time.monotonic() + 1.0   # art can arrive a moment late

            if art_due and time.monotonic() >= art_due:
                art_due = None
                overlay.hues = await album_hues(info) or overlay.hues

            position = get_position(session, overlay.playing)
            passed = [n for n, (seconds, _) in enumerate(lyrics) if seconds <= position]
            if passed:
                n = passed[-1]
                seconds, text = lyrics[n]
                end = lyrics[n + 1][0] if n + 1 < len(lyrics) else seconds + 4
                overlay.duration = end - seconds
                if n != overlay.index:
                    overlay.started = time.monotonic() - (position - seconds)
                overlay.line = text
                overlay.lines = [t for _, t in lyrics]
                overlay.index = n
        else:
            overlay.playing = False

        await asyncio.sleep(0.1)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)   # lets Ctrl+C close the app
    app = QApplication(sys.argv)
    overlay = Overlay()
    overlay.show()
    # The music checker runs in the background so the animation stays smooth
    threading.Thread(target=lambda: asyncio.run(watch_music(overlay)), daemon=True).start()
    sys.exit(app.exec())
