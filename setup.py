from setuptools import setup, find_packages

setup(
    name="clipforge",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "yt-dlp>=2024.1.0",
        "openai-whisper>=20231117",
        "ffmpeg-python>=0.2.0",
        "click>=8.1.0",
    ],
    entry_points={
        "console_scripts": [
            "clipforge=clipforge.cli:main",
        ],
    },
    python_requires=">=3.10",
)
