"""Extract, crop, and compile video clips using FFmpeg."""

import os
import subprocess
import shutil
from pathlib import Path


OUTPUT_DIR = Path(__file__).parent.parent / "output"


def check_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise RuntimeError(
            "FFmpeg not found. Install it: brew install ffmpeg (macOS) "
            "or see https://ffmpeg.org/download.html"
        )


def extract_clip(
    video_path: str,
    start: float,
    end: float,
    output_path: str,
    vertical: bool = True,
) -> str:
    """
    Extract a clip from a video between start and end seconds.

    If vertical=True, crops to 9:16 aspect ratio (centered).
    """
    check_ffmpeg()

    filters = []
    if vertical:
        # Center-crop to 9:16
        filters.append("crop=ih*9/16:ih")

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-to", str(end),
        "-i", video_path,
    ]

    if filters:
        cmd.extend(["-vf", ",".join(filters)])

    cmd.extend([
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "fast",
        output_path,
    ])

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def burn_subtitles(video_path: str, srt_path: str, output_path: str) -> str:
    """Burn SRT subtitles into a video."""
    check_ffmpeg()

    # Style: white text, bold, with a semi-transparent black background
    style = (
        "FontSize=22,FontName=Arial,Bold=1,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,"
        "BorderStyle=4,BackColour=&H80000000,Outline=0"
    )

    # Escape special characters in path for FFmpeg filter
    escaped_srt = srt_path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", f"subtitles='{escaped_srt}':force_style='{style}'",
        "-c:v", "libx264",
        "-c:a", "copy",
        "-preset", "fast",
        output_path,
    ]

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def concatenate_clips(clip_paths: list[str], output_path: str) -> str:
    """Concatenate multiple clips into one video using FFmpeg concat demuxer."""
    check_ffmpeg()

    # Create a temporary file list for FFmpeg concat
    list_path = output_path + ".filelist.txt"
    try:
        with open(list_path, "w") as f:
            for clip in clip_paths:
                escaped = clip.replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", list_path,
            "-c:v", "libx264",
            "-c:a", "aac",
            "-preset", "fast",
            output_path,
        ]

        subprocess.run(cmd, check=True, capture_output=True)
    finally:
        if os.path.exists(list_path):
            os.remove(list_path)

    return output_path


def compile_highlights(
    video_path: str,
    highlights: list[dict],
    output_dir: str | None = None,
    vertical: bool = True,
    subtitles_srt: str | None = None,
) -> str:
    """
    Full pipeline: extract highlight clips from a video and compile them.

    Args:
        video_path: path to the source video
        highlights: list of {start, end, ...} dicts
        output_dir: where to save output (default: ./output/)
        vertical: crop to 9:16 for shorts
        subtitles_srt: optional path to .srt file to burn in

    Returns:
        Path to the final compiled video.
    """
    output_dir = output_dir or str(OUTPUT_DIR)
    os.makedirs(output_dir, exist_ok=True)

    video_name = Path(video_path).stem
    clip_paths = []

    # Sort highlights by start time
    sorted_highlights = sorted(highlights, key=lambda h: h["start"])

    for i, h in enumerate(sorted_highlights):
        clip_out = os.path.join(output_dir, f"{video_name}_clip_{i:03d}.mp4")
        extract_clip(video_path, h["start"], h["end"], clip_out, vertical=vertical)
        clip_paths.append(clip_out)
        print(f"  Extracted clip {i+1}/{len(sorted_highlights)}: {h.get('reason', '')}")

    if not clip_paths:
        raise ValueError("No clips were extracted")

    # Concatenate all clips
    compiled_path = os.path.join(output_dir, f"{video_name}_compiled.mp4")
    concatenate_clips(clip_paths, compiled_path)

    # Optionally burn subtitles
    if subtitles_srt:
        subtitled_path = os.path.join(output_dir, f"{video_name}_final.mp4")
        burn_subtitles(compiled_path, subtitles_srt, subtitled_path)
        return subtitled_path

    return compiled_path
