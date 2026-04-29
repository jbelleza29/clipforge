# ClipForge

Turn YouTube/Twitch videos into short-form compilations (TikTok, YouTube Shorts) automatically.

**Pipeline:** Download → Transcribe → Detect Highlights → Crop to 9:16 → Burn Captions → Compile

## Prerequisites

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html) (`brew install ffmpeg` on macOS)
- [Ollama](https://ollama.ai) (for AI highlight detection — optional)

## Setup

```bash
# Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install
pip install -e .

# Pull an LLM for highlight detection (optional)
ollama pull llama3
```

## Usage

### CLI

```bash
# Basic — process a YouTube video
clipforge https://youtube.com/watch?v=abc123

# Multiple videos, 3 highlights each, using the small Whisper model
clipforge url1 url2 url3 -n 3 --whisper-model small

# Keep original aspect ratio, skip subtitles
clipforge url1 --no-vertical --no-subtitles

# Custom output directory
clipforge url1 -o my_shorts/
```

### Python

```python
from clipforge.pipeline import run

results = run(
    urls=["https://youtube.com/watch?v=abc123"],
    highlight_count=5,
    model_size="medium",      # whisper model
    llm_model="llama3",       # ollama model
    vertical=True,            # 9:16 crop
    add_subtitles=True,       # burn captions
)
```

### Manual timestamps (skip AI detection)

```python
from clipforge.pipeline import run

results = run(
    urls=["https://youtube.com/watch?v=abc123"],
    manual_timestamps={
        "https://youtube.com/watch?v=abc123": [
            (12.5, 25.0),   # start, end in seconds
            (45.0, 58.0),
            (120.0, 135.5),
        ],
    },
)
```

## Stack

| Component | Tool | Cost |
|-----------|------|------|
| Download | yt-dlp | Free |
| Transcription | OpenAI Whisper (local) | Free |
| Highlight detection | Ollama + llama3 (local) | Free |
| Video editing | FFmpeg | Free |
| Captions | Whisper timestamps + FFmpeg | Free |

## Tips

- **GPU acceleration**: Whisper runs much faster with a GPU. On Mac, it uses Metal (MPS) automatically.
- **Whisper model sizes**: `tiny` (fastest, least accurate) → `large` (slowest, most accurate). `medium` is a good default.
- **Twitch VODs**: yt-dlp handles Twitch clips and VODs. Download VODs promptly as they expire.
