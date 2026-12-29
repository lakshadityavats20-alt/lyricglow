# lyricglow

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

       py overlay.py

Clicks pass through the overlay. To close it, click the Command Prompt window and press **Ctrl+C**.

## Customize

Open `overlay.py` in Notepad, change the settings near the top, save and run it again.

| Setting | What it changes |
|---|---|
| `STYLE` | `"chat"`, `"bubbles"` or `"pop"` |
| `FONT_SIZE` | Text size |
| `DIM` | How dark the chat backdrop is |
| `GLOW_WIDTH` | How far the edge glow spreads |
| `SASS_CHANCE` | How often emoji stickers appear (0 to 1) |
| `HYPE_ARTIST` | Artist who gets extra emojis (lowercase) |
| `BURST` | Number of emojis in each burst |

## Problems?

- **`py` is not recognized:** install Python, then open a new Command Prompt.
- **`No module named ...`:** run the install command again.
- **No lyrics:** some songs have no synced lyrics on LRCLIB. Try a popular song.
- **Nothing happens:** check that your player appears in Windows' media controls, and pause other players.
- **Choppy:** lower `BURST` and `GLOW_WIDTH`, or set `DIM = 0`.

## Limits

It works over your desktop, not on the lock screen, and covers the main screen only.
