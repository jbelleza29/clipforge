"""End-to-end pipeline: download -> transcribe -> highlight -> compile."""

import os
from pathlib import Path

from .downloader import download_video
from .transcriber import transcribe, generate_srt, parse_srt
from .highlights import find_highlights_ollama, find_highlights_manual
from .editor import compile_highlights


def run(
    urls: list[str],
    highlight_count: int = 5,
    model_size: str = "medium",
    llm_model: str = "llama3",
    vertical: bool = True,
    add_subtitles: bool = True,
    manual_timestamps: dict[str, list[tuple[float, float]]] | None = None,
    output_dir: str = "output",
) -> list[str]:
    """
    Run the full clip compilation pipeline.

    Args:
        urls: list of YouTube/Twitch/etc URLs
        highlight_count: how many highlights to extract per video
        model_size: Whisper model size (tiny/base/small/medium/large)
        llm_model: Ollama model for highlight detection
        vertical: crop to 9:16 for shorts
        add_subtitles: burn transcription captions into the video
        manual_timestamps: optional {url: [(start, end), ...]} to skip LLM detection
        output_dir: where to save results

    Returns:
        List of paths to compiled videos.
    """
    os.makedirs(output_dir, exist_ok=True)
    results = []

    for url in urls:
        print(f"\n{'='*60}")
        print(f"Processing: {url}")
        print(f"{'='*60}")

        # Step 1: Download
        print("\n[1/4] Downloading...")
        video_path = download_video(url, output_dir=os.path.join(output_dir, "downloads"))
        print(f"  Saved to: {video_path}")

        # Step 2: Transcribe (reuse existing SRT if present)
        transcript_dir = os.path.join(output_dir, "transcripts")
        os.makedirs(transcript_dir, exist_ok=True)
        video_name = Path(video_path).stem
        srt_path = os.path.join(transcript_dir, f"{video_name}.srt")

        if os.path.exists(srt_path):
            print(f"\n[2/4] Reusing existing transcript: {srt_path}")
            segments = parse_srt(srt_path)
            print(f"  Segments: {len(segments)}")
        else:
            print(f"\n[2/4] Transcribing (Whisper {model_size})...")
            transcript = transcribe(video_path, model_size=model_size)
            segments = transcript["segments"]
            print(f"  Language: {transcript['language']}")
            print(f"  Segments: {len(segments)}")

            with open(srt_path, "w") as f:
                f.write(generate_srt(segments))
            print(f"  Subtitles saved: {srt_path}")

        # Step 3: Find highlights
        print(f"\n[3/4] Finding highlights...")
        if manual_timestamps and url in manual_timestamps:
            highlights = find_highlights_manual(
                segments,
                manual_timestamps[url],
            )
            print(f"  Using {len(highlights)} manual timestamps")
        else:
            highlights = find_highlights_ollama(
                segments,
                count=highlight_count,
                model=llm_model,
            )
            print(f"  Found {len(highlights)} highlights:")
            for h in highlights:
                print(f"    [{h['start']:.1f}s - {h['end']:.1f}s] {h.get('reason', '')}")

        # Step 4: Compile
        print(f"\n[4/4] Compiling clips...")
        compiled_path = compile_highlights(
            video_path,
            highlights,
            output_dir=os.path.join(output_dir, "compiled"),
            vertical=vertical,
            subtitles_srt=srt_path if add_subtitles else None,
        )
        print(f"  Final video: {compiled_path}")
        results.append(compiled_path)

    return results
