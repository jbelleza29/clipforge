# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

ClipForge turns long-form YouTube/Twitch videos into short-form vertical compilations (TikTok / YT Shorts). It is a Python CLI + library that orchestrates a four-stage pipeline of external tools — every stage runs locally, no paid APIs.

## External dependencies (must be installed on host)

- **FFmpeg** binary on `PATH` — required at runtime; `editor.py` shells out to it for clip extraction, concatenation, and subtitle burn-in. `check_ffmpeg()` raises if missing.
- **Ollama server** reachable on `http://localhost:11434` — required only when AI highlight detection is used (default). `highlights.py` talks to the HTTP API directly (no `ollama` CLI dependency); the desktop app or `ollama serve` both work. Skipped entirely when `manual_timestamps` is provided.
- **Whisper model weights** — downloaded on first run by `whisper.load_model(model_size)`.

These are not pip-installable; failures here surface as `RuntimeError` from inside `editor.py` / `highlights.py`, not at import time.

## Common commands

```bash
# Install (editable) — registers the `clipforge` console script
pip install -e .

# Run the pipeline
clipforge <url> [<url>...] [-n N] [-w tiny|base|small|medium|large] [--llm MODEL] [--no-vertical] [--no-subtitles] [-o DIR]

# Pull an Ollama model (one-time, for highlight detection)
ollama pull llama3
```

There is no test runner, linter, or formatter configured — `tests/` is empty and `setup.py` declares no dev extras.

## Architecture

The pipeline is a linear, file-on-disk handoff between four modules orchestrated by [clipforge/pipeline.py](clipforge/pipeline.py)'s `run()`:

1. **[downloader.py](clipforge/downloader.py)** — `yt-dlp` → mp4 in `output/downloads/`. Note `yt-dlp` may rewrite the extension after merging streams; `download_video` handles this by checking for the `.mp4` variant of the prepared filename.
2. **[transcriber.py](clipforge/transcriber.py)** — Whisper (local) → `{text, language, segments[{start,end,text,words}]}`. Word-level timestamps are always requested. `generate_srt()` converts segments to SRT.
3. **[highlights.py](clipforge/highlights.py)** — two backends:
   - `find_highlights_ollama()` POSTs to Ollama's `/api/generate` (streaming, `format: "json"`) and accumulates response tokens, then `_parse_highlights()` extracts the JSON array from the output (uses `[`/`]` boundary search as a safety net, even though grammar-constrained mode usually returns clean JSON).
   - `find_highlights_manual()` bypasses the LLM entirely and just wraps caller-supplied `(start, end)` tuples.
4. **[editor.py](clipforge/editor.py)** — `compile_highlights()` extracts each clip via FFmpeg (optional center-crop `crop=ih*9/16:ih` for vertical), concatenates via FFmpeg's concat demuxer (writes a temp `.filelist.txt` next to the output), then optionally burns SRT subtitles in a second pass with a hardcoded ASS style.

The CLI in [cli.py](clipforge/cli.py) is a thin Click wrapper — all logic lives in `pipeline.run()`, which is the supported library entry point.

### Output layout

Everything lands under the `output_dir` passed to `run()` (default `output/`):
- `output/downloads/` — raw downloaded videos
- `output/transcripts/` — `<video>.srt`
- `output/compiled/` — per-clip mp4s, `<video>_compiled.mp4` (concatenated), and `<video>_final.mp4` (with subtitles, when enabled)

Note: [downloader.py](clipforge/downloader.py) and [editor.py](clipforge/editor.py) define their own module-level `DOWNLOADS_DIR` / `OUTPUT_DIR` constants pointing at repo-root `downloads/` and `output/` as fallbacks, but `pipeline.run()` always passes explicit paths so those defaults only apply when the modules are used directly.

### Key invariants when modifying the pipeline

- Highlights flow as `list[dict]` with `start` / `end` (seconds, float) and an optional `reason`. `_parse_highlights` validates `start`/`end` presence; the editor sorts by `start` before extracting.
- Subtitles are burned **after** concatenation, against the original full-video SRT — timestamps in the SRT therefore do not match the compiled clip timeline. If you change clip ordering or add per-clip SRTs, the subtitle pass needs rethinking.
- The Ollama call streams from the HTTP API with a 90s **per-read** idle timeout (`OLLAMA_IDLE_TIMEOUT` in [highlights.py](clipforge/highlights.py)) — there's no overall wall-clock cap and no retry loop. A real hang surfaces as `socket.timeout` after 90s of zero bytes; cold-start model loading is covered by the same window.
