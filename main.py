"""Video converter CLI - compress videos using CV2 + FFmpeg pipeline."""

import sys
import logging
from pathlib import Path
from tqdm import tqdm

from config import INPUT_DIR, OUTPUT_DIR, VIDEO_EXTENSIONS
from converter import convert_video, scan_input_folder, check_ffmpeg


def setup_logging(verbose: bool = True):
    """Setup logging configuration."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(message)s',
        handlers=[logging.StreamHandler(sys.stdout)]
    )


def print_usage():
    """Print usage instructions."""
    print("""Video Converter - Compress videos with CV2 + FFmpeg

Usage:
  python main.py <video_file>     Test mode: convert single file
  python main.py                  Prod mode: convert all videos in input/

Directories:
  input/     - Place source videos here
  output/    - Compressed videos saved here

Examples:
  python main.py myvideo.mp4      Convert specific file
  python main.py                  Process all videos in input/
""")


def test_mode_single(file_path: str):
    """Convert a single video file (test mode)."""
    input_path = Path(file_path)
    
    # Check if file exists as provided
    if not input_path.exists():
        # Try input/ folder
        input_path = INPUT_DIR / file_path
        if not input_path.exists():
            print(f"Error: File not found: {file_path}")
            print(f"Checked: {Path(file_path).absolute()}")
            print(f"Checked: {input_path}")
            return False
    
    # Check extension
    if input_path.suffix.lower() not in VIDEO_EXTENSIONS:
        print(f"Warning: {input_path.suffix} may not be a supported video format")
    
    print(f"Test mode: Converting {input_path.name}")
    print(f"Input: {input_path}")
    print(f"Output: {OUTPUT_DIR}")
    print("-" * 50)
    
    # Create progress callback
    pbar = None
    def progress_callback(current, total):
        nonlocal pbar
        if pbar is None and total > 0:
            pbar = tqdm(total=total, desc="Processing frames", unit="frame")
        if pbar:
            pbar.n = current
            pbar.refresh()
    
    success = convert_video(input_path, progress_callback=progress_callback)
    
    if pbar:
        pbar.close()
    
    if success:
        print("\n✓ Conversion successful!")
    else:
        print("\n✗ Conversion failed!")
    
    return success


def prod_mode_batch():
    """Convert all videos in input folder (prod mode)."""
    print("Prod mode: Batch processing all videos in input/")
    print(f"Input folder: {INPUT_DIR}")
    print(f"Output folder: {OUTPUT_DIR}")
    print("-" * 50)
    
    # Check FFmpeg
    if not check_ffmpeg():
        print("Error: FFmpeg is required but not found in PATH")
        print("Please install FFmpeg: https://ffmpeg.org/download.html")
        return False
    
    # Scan for videos
    videos = scan_input_folder()
    
    if not videos:
        print(f"No video files found in {INPUT_DIR}")
        print(f"Supported formats: {', '.join(sorted(VIDEO_EXTENSIONS))}")
        print("\nPlace videos in the input/ folder and run again.")
        return False
    
    print(f"Found {len(videos)} video(s) to process:")
    for v in videos:
        size_mb = v.stat().st_size / (1024 * 1024)
        print(f"  - {v.name} ({size_mb:.1f} MB)")
    print("-" * 50)
    
    # Process each video
    success_count = 0
    fail_count = 0
    
    for video_path in videos:
        print(f"\n>>> Processing: {video_path.name}")
        
        success = convert_video(video_path)
        
        if success:
            success_count += 1
        else:
            fail_count += 1
    
    # Summary
    print("\n" + "=" * 50)
    print("Batch processing complete!")
    print(f"Successful: {success_count}")
    print(f"Failed: {fail_count}")
    print(f"Total: {len(videos)}")
    
    return fail_count == 0


def main():
    """Main entry point."""
    setup_logging(verbose=True)
    
    if len(sys.argv) > 1:
        # Test mode: convert single file
        if sys.argv[1] in ('-h', '--help', 'help'):
            print_usage()
            return 0
        return 0 if test_mode_single(sys.argv[1]) else 1
    else:
        # Prod mode: batch process
        return 0 if prod_mode_batch() else 1


if __name__ == '__main__':
    sys.exit(main())
