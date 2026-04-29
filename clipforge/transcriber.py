"""Transcribe videos using OpenAI Whisper and extract word-level timestamps."""

import whisper


def transcribe(video_path: str, model_size: str = "medium") -> dict:
    """
    Transcribe a video file and return segments with timestamps.

    Returns dict with keys:
        - text: full transcript string
        - segments: list of {start, end, text} dicts
        - language: detected language
    """
    model = whisper.load_model(model_size)
    result = model.transcribe(video_path, word_timestamps=True)

    return {
        "text": result["text"],
        "language": result.get("language", "en"),
        "segments": [
            {
                "start": seg["start"],
                "end": seg["end"],
                "text": seg["text"].strip(),
                "words": seg.get("words", []),
            }
            for seg in result["segments"]
        ],
    }


def format_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS,mmm format for SRT."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def generate_srt(segments: list[dict]) -> str:
    """Generate SRT subtitle content from transcript segments."""
    lines = []
    for i, seg in enumerate(segments, 1):
        start = format_timestamp(seg["start"])
        end = format_timestamp(seg["end"])
        lines.append(f"{i}")
        lines.append(f"{start} --> {end}")
        lines.append(seg["text"])
        lines.append("")
    return "\n".join(lines)
