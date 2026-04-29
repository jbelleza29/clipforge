"""Identify notable/highlight moments from a transcript."""

import json
import sys
import time
import urllib.error
import urllib.request


OLLAMA_HOST = "http://localhost:11434"
# Per-read timeout. 90s comfortably covers cold-start model loading
# while still flagging a genuine hang (network drop, stuck server).
OLLAMA_IDLE_TIMEOUT = 90


HIGHLIGHT_PROMPT = """You are a video editor picking the best moments for a short-form compilation (TikTok/YouTube Shorts).

Below is the transcript. Each line is formatted as `[START - END] text`, where START and END are floating-point seconds from the start of the video (e.g. `[42.5 - 58.3]` means the segment runs from 42.5s to 58.3s).

{transcript}

Pick the {count} most engaging, funny, or notable moments. Constraints:
- Each highlight must be 8-20 seconds long (end - start).
- Use the exact second values from the transcript above — do not invent timestamps.
- Highlights should not overlap.

Return ONLY a valid JSON array, no other text. Each object has:
- "start": start time in seconds (decimal number)
- "end": end time in seconds (decimal number, must be greater than start)
- "reason": one-line description of why this moment is notable

Example:
[
  {{"start": 42.5, "end": 58.3, "reason": "Hilarious reaction to unexpected event"}},
  {{"start": 145.0, "end": 158.7, "reason": "Key insight about the topic"}}
]
"""

MIN_HIGHLIGHT_DURATION = 3.0


def format_transcript_for_llm(segments: list[dict]) -> str:
    """Format transcript segments with explicit seconds-based timestamps."""
    lines = []
    for seg in segments:
        lines.append(f"[{seg['start']:.1f} - {seg['end']:.1f}] {seg['text']}")
    return "\n".join(lines)


def find_highlights_ollama(
    segments: list[dict],
    count: int = 5,
    model: str = "llama3",
) -> list[dict]:
    """
    Use a local Ollama LLM to pick notable moments from the transcript.

    Streams tokens from the Ollama HTTP API at OLLAMA_HOST. Requires the
    Ollama server to be running (the desktop app, or `ollama serve`).
    """
    transcript = format_transcript_for_llm(segments)
    prompt = HIGHLIGHT_PROMPT.format(transcript=transcript, count=count)

    payload = json.dumps(
        {
            "model": model,
            "prompt": prompt,
            "format": "json",
            "stream": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    print(f"  Querying Ollama ({model}) — streaming response...", flush=True)
    t0 = time.time()
    chunks: list[str] = []
    token_count = 0
    try:
        with urllib.request.urlopen(req, timeout=OLLAMA_IDLE_TIMEOUT) as resp:
            for line in resp:
                if not line.strip():
                    continue
                event = json.loads(line)
                if "error" in event:
                    raise RuntimeError(f"Ollama error: {event['error']}")
                token = event.get("response", "")
                if token:
                    chunks.append(token)
                    token_count += 1
                    if token_count % 25 == 0:
                        sys.stdout.write(".")
                        sys.stdout.flush()
                if event.get("done"):
                    break
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        try:
            err_msg = json.loads(body).get("error", body)
        except json.JSONDecodeError:
            err_msg = body
        if e.code == 404 and "not found" in err_msg.lower():
            raise RuntimeError(
                f"Ollama model {model!r} not installed. Run "
                f"`ollama pull {model}` and try again. "
                f"(server said: {err_msg})"
            ) from e
        raise RuntimeError(f"Ollama returned HTTP {e.code}: {err_msg}") from e
    except urllib.error.URLError as e:
        if isinstance(e.reason, ConnectionRefusedError):
            raise RuntimeError(
                f"Cannot reach Ollama at {OLLAMA_HOST}. Start the Ollama "
                "desktop app or run `ollama serve`. If Ollama isn't "
                "installed, get it from https://ollama.ai and run "
                f"`ollama pull {model}`."
            ) from e
        raise RuntimeError(f"Ollama HTTP error: {e}") from e

    print(
        f"\n  Ollama responded in {time.time() - t0:.1f}s ({token_count} tokens)",
        flush=True,
    )
    return _parse_highlights("".join(chunks))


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
    text = raw_output.strip()

    start_idx = text.find("[")
    end_idx = text.rfind("]")

    if start_idx == -1 or end_idx == -1:
        raise ValueError(f"No JSON array found in LLM output:\n{text}")

    json_str = text[start_idx : end_idx + 1]
    highlights = json.loads(json_str)

    valid = []
    for h in highlights:
        if "start" not in h or "end" not in h:
            raise ValueError(f"Highlight missing start/end: {h}")
        duration = h["end"] - h["start"]
        if duration < MIN_HIGHLIGHT_DURATION:
            print(
                f"  Skipping too-short highlight ({duration:.2f}s, "
                f"{h['start']}-{h['end']}): {h.get('reason', '')}"
            )
            continue
        valid.append(h)

    if not valid:
        raise ValueError(
            f"No highlights met the {MIN_HIGHLIGHT_DURATION}s minimum. "
            f"The model likely emitted timestamps in the wrong units. Raw output:\n{text}"
        )

    return valid
