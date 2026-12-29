# lyricglow

<img src="icon.png" width="96" alt="lyricglow icon">

Synced lyrics on your Windows desktop with chat bubbles, album-colored glow and emoji bursts.

Inspired by Lumn and Verci. Lyrics come from [LRCLIB](https://lrclib.net). Built with help from Claude.

## What you need

- Windows 10 or 11
- [Python](https://www.python.org/downloads/) (if the installer offers "Add python.exe to PATH", tick it)
- Spotify, or another player that works with Windows media controls (tested with Spotify)
- An internet connection

## Install

1. On this page, click the green **Code** button, then **Download ZIP**.
2. Right-click the ZIP and choose **Extract All**.
3. Open the extracted folder that contains `overlay.py`.
4. Click the address bar, type `cmd` and press Enter.
5. In the window that opens, run:

       py -m pip install -r requirements.txt

## Run

1. Play a song in your music player.
2. In the same window, run:

       py app.py

Clicks pass through the overlay. To open settings or quit, right-click the lyricglow icon near the clock.

## Customize

Use the settings window to change the theme, lyric style, font, text size, backdrop, glow and emojis. Your choices are saved.

## Problems?

- **`py` is not recognized:** install Python, then open a new Command Prompt.
- **`No module named ...`:** run the install command again.
- **No lyrics:** some songs have no synced lyrics on LRCLIB. Try a popular song.
- **Nothing happens:** check that your player appears in Windows' media controls, and pause other players.
- **Choppy:** turn down the burst emojis, glow width and backdrop darkness in settings.

## Limits

It works over your desktop, not on the lock screen, and covers the main screen only.
