import asyncio
import re
from datetime import datetime, timezone

import requests
from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
)

def get_lyrics(title, artist):
    response = requests.get(
        "https://lrclib.net/api/search",
        params={"track_name": title, "artist_name": artist},
        timeout=10,
    )
    response.raise_for_status()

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

def get_position(session):
    timeline = session.get_timeline_properties()
    position = timeline.position.total_seconds()
    # Windows updates the position only now and then, so add the time since
    if session.get_playback_info().playback_status == Status.PLAYING:
        elapsed = datetime.now(timezone.utc) - timeline.last_updated_time
        position += elapsed.total_seconds()
    return position

async def main():
    manager = await MediaManager.request_async()
    current_song = None
    lyrics = []
    last_line = None

    while True:
        session = manager.get_current_session()
        if session:
            info = await session.try_get_media_properties_async()
            song = (info.title, info.artist)

            if song != current_song:
                current_song = song
                last_line = None
                print(f"\n--- {info.title} by {info.artist} ---")
                lyrics = get_lyrics(*song)
                if not lyrics:
                    print("No synced lyrics found")

            position = get_position(session)
            passed = [text for time, text in lyrics if time <= position]
            if passed and passed[-1] != last_line:
                last_line = passed[-1]
                print(last_line)

        await asyncio.sleep(0.2)

asyncio.run(main())