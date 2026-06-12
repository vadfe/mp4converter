"""Configuration settings for video converter."""

import os
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"

# Ensure directories exist
for d in [INPUT_DIR, OUTPUT_DIR, TEMP_DIR]:
    d.mkdir(exist_ok=True)

# Video conversion settings
TARGET_WIDTH = 1280
TARGET_HEIGHT = 720
TARGET_FPS = 30
VIDEO_CODEC = "libx264"
VIDEO_BITRATE = "2500k"  # ~2.5 Mbps for 3-4 min = ~25-30 MB
AUDIO_CODEC = "aac"
AUDIO_BITRATE = "128k"

# Supported video extensions
VIDEO_EXTENSIONS = {'.mp4', '.avi', '.mkv', '.mov', '.flv', '.wmv', '.m4v'}

# FFmpeg settings
FFMPEG_PRESET = "medium"  # Speed/compression trade-off
FFMPEG_CRF = 23  # Quality (lower = better, 18-28 is sane range)
