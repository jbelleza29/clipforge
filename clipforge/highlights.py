"""Identify notable/highlight moments from a transcript."""

import json
import subprocess
import shutil


HIGHLIGHT_PROMPT = """You are a video editor picking the best moments for a short-form compilation (TikTok/YouTube Shorts).

Here is the transcript with timestamps:

{transcript}

Pick the {count} most engaging, funny, or notable moments. For each moment, return a JSON array of objects with:
- "start": start time in seconds
- "end": end time in seconds
- "reason": one-line description of why this moment is notable

Return ONLY valid JSON, no other text. Example:
[
  {{"start": 12.5, "end": 25.0, "reason": "Hilarious reaction to unexpected event"}},
  {{"start": 45.0, "end": 58.0, "reason": "Key insight about the topic"}}
]
"""


def format_transcript_for_llm(segments: list[dict]) -> str:
    """Format transcript segments into a readable string with timestamps."""
    lines = []
    for seg in segments:
        start = _seconds_to_ts(seg["start"])
        end = _seconds_to_ts(seg["end"])
        lines.append(f"[{start} - {end}] {seg['text']}")
    return "\n".join(lines)


def _seconds_to_ts(s: float) -> str:
    mins = int(s // 60)
    secs = int(s % 60)
    return f"{mins:02d}:{secs:02d}"


def find_highlights_ollama(
    segments: list[dict],
    count: int = 5,
    model: str = "llama3",
) -> list[dict]:
    """
    Use a local Ollama LLM to pick notable moments from the transcript.

    Requires Ollama running locally: https://ollama.ai
    """
    if not shutil.which("ollama"):
        raise RuntimeError(
            "Ollama not found. Install it from https://ollama.ai "
            "and pull a model: ollama pull llama3"
        )

    transcript = format_transcript_for_llm(segments)
    prompt = HIGHLIGHT_PROMPT.format(transcript=transcript, count=count)

    result = subprocess.run(
        ["ollama", "run", model, prompt],
        capture_output=True,
        text=True,
        timeout=120,
    )

    if result.returncode != 0:
        raise RuntimeError(f"Ollama error: {result.stderr}")

    return _parse_highlights(result.stdout)


def find_highlights_manual(
    segments: list[dict],
    timestamps: list[tuple[float, float]],
) -> list[dict]:
    """
    Manually specify highlight timestamps as (start, end) tuples in seconds.

    Use this when you already know which parts you want.
    """
    return [
        {
            "start": start,
            "end": end,
            "reason": "manually selected",
        }
        for start, end in timestamps
    ]


def _parse_highlights(raw_output: str) -> list[dict]:
    """Extract JSON from LLM output, handling potential wrapper text."""
    # Find the JSON array in the output
    text = raw_output.strip()

    # Try to find [ ... ] in the output
    start_idx = text.find("[")
    end_idx = text.rfind("]")

    if start_idx == -1 or end_idx == -1:
        raise ValueError(f"No JSON array found in LLM output:\n{text}")

    json_str = text[start_idx : end_idx + 1]
    highlights = json.loads(json_str)

    # Validate structure
    for h in highlights:
        if "start" not in h or "end" not in h:
            raise ValueError(f"Highlight missing start/end: {h}")

    return highlights
