"""CLI entry point for ClipForge."""

import click

from .pipeline import run


@click.command()
@click.argument("urls", nargs=-1, required=True)
@click.option("--highlights", "-n", default=5, help="Number of highlights per video")
@click.option(
    "--whisper-model", "-w",
    default="medium",
    type=click.Choice(["tiny", "base", "small", "medium", "large"]),
    help="Whisper model size (larger = slower but more accurate)",
)
@click.option("--llm", default="llama3", help="Ollama model for highlight detection")
@click.option("--no-vertical", is_flag=True, help="Keep original aspect ratio (no 9:16 crop)")
@click.option("--no-subtitles", is_flag=True, help="Skip burning subtitles into the video")
@click.option("--output", "-o", default="output", help="Output directory")
def main(urls, highlights, whisper_model, llm, no_vertical, no_subtitles, output):
    """
    ClipForge - Turn long videos into short-form compilations.

    Pass one or more YouTube/Twitch URLs to download, transcribe,
    find highlights, and compile into vertical shorts.

    Examples:

        clipforge https://youtube.com/watch?v=abc123

        clipforge url1 url2 url3 -n 3 --whisper-model small

        clipforge url1 --no-vertical --no-subtitles -o my_output/
    """
    results = run(
        urls=list(urls),
        highlight_count=highlights,
        model_size=whisper_model,
        llm_model=llm,
        vertical=not no_vertical,
        add_subtitles=not no_subtitles,
        output_dir=output,
    )

    click.echo(f"\nDone! {len(results)} video(s) compiled:")
    for path in results:
        click.echo(f"  {path}")


if __name__ == "__main__":
    main()
