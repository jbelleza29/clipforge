"""Download videos from YouTube, Twitch, and other platforms using yt-dlp."""

import os
from pathlib import Path

import yt_dlp


DOWNLOADS_DIR = Path(__file__).parent.parent / "downloads"


def download_video(url: str, output_dir: str | None = None) -> str:
    """Download a video and return the path to the downloaded file."""
    output_dir = output_dir or str(DOWNLOADS_DIR)
    os.makedirs(output_dir, exist_ok=True)

    output_template = os.path.join(output_dir, "%(title)s_%(id)s.%(ext)s")

    opts = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl": output_template,
        "merge_output_format": "mp4",
        "quiet": False,
        "no_warnings": False,
    }

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        # yt-dlp may change extension after merge
        mp4_path = Path(filename).with_suffix(".mp4")
        if mp4_path.exists():
            return str(mp4_path)
        return filename


def download_many(urls: list[str], output_dir: str | None = None) -> list[str]:
    """Download multiple videos. Returns list of file paths."""
    paths = []
    for url in urls:
        try:
            path = download_video(url, output_dir)
            paths.append(path)
            print(f"Downloaded: {path}")
        except Exception as e:
            print(f"Failed to download {url}: {e}")
    return paths
