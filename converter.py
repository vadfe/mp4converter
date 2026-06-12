"""Video converter using CV2 + FFmpeg pipeline."""

import cv2
import os
import subprocess
import shutil
import time
from pathlib import Path
from typing import Optional, Callable
import logging

from config import (
    TEMP_DIR, OUTPUT_DIR,
    TARGET_WIDTH, TARGET_HEIGHT, TARGET_FPS,
    VIDEO_CODEC, VIDEO_BITRATE,
    AUDIO_CODEC, AUDIO_BITRATE,
    FFMPEG_PRESET, FFMPEG_CRF
)


logger = logging.getLogger(__name__)


def check_ffmpeg() -> bool:
    """Check if FFmpeg is installed and available."""
    try:
        result = subprocess.run(
            ['ffmpeg', '-version'],
            capture_output=True,
            text=True,
            check=True
        )
        version_line = result.stdout.split('\n')[0]
        logger.info(f"FFmpeg found: {version_line}")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.error("FFmpeg not found! Please install FFmpeg and add to PATH.")
        return False


def get_video_info(video_path: Path) -> dict:
    """Get video information using CV2."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duration = frame_count / fps if fps > 0 else 0
    
    cap.release()
    
    return {
        'fps': fps,
        'frame_count': frame_count,
        'width': width,
        'height': height,
        'duration': duration
    }


def compress_video_cv2(
    input_path: Path,
    output_path: Path,
    progress_callback: Optional[Callable[[int, int], None]] = None
) -> bool:
    """
    Compress video using CV2 (video only, no audio).
    Returns True on success.
    """
    logger.info(f"[CV2] Starting video compression: {input_path.name}")
    
    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        logger.error(f"[CV2] Cannot open video: {input_path}")
        return False
    
    # Get source properties
    src_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    src_fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    # Calculate target dimensions (maintain aspect ratio)
    aspect = src_width / src_height
    if aspect > (TARGET_WIDTH / TARGET_HEIGHT):
        new_width = TARGET_WIDTH
        new_height = int(TARGET_WIDTH / aspect)
    else:
        new_height = TARGET_HEIGHT
        new_width = int(TARGET_HEIGHT * aspect)
    
    # Ensure dimensions are even (required for H.264)
    new_width = new_width if new_width % 2 == 0 else new_width - 1
    new_height = new_height if new_height % 2 == 0 else new_height - 1
    
    # For high FPS sources (like 60fps), we can skip frames to speed up
    # Target output is 30fps anyway
    frame_skip = 1
    if src_fps > TARGET_FPS:
        frame_skip = max(1, round(src_fps / TARGET_FPS))
        logger.info(f"[CV2] Source FPS ({src_fps:.1f}) > target ({TARGET_FPS}), frame skip = {frame_skip}")
    
    target_fps = TARGET_FPS  # Always output at target FPS
    
    logger.info(f"[CV2] Source: {src_width}x{src_height} @ {src_fps:.2f}fps, {total_frames} frames")
    logger.info(f"[CV2] Target: {new_width}x{new_height} @ {target_fps:.2f}fps")
    
    # Setup video writer with H.264 codec
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(output_path), fourcc, target_fps, (new_width, new_height))
    
    if not out.isOpened():
        logger.error(f"[CV2] Cannot create output video writer")
        cap.release()
        return False
    
    # Process frames
    frame_idx = 0
    written_frames = 0
    start_time = time.time()
    last_log_time = start_time
    success = False
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_idx += 1
            
            # Skip frames if needed (for high FPS sources)
            if frame_idx % frame_skip != 0:
                continue
            
            # Resize frame
            resized = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)
            out.write(resized)
            written_frames += 1
            
            # Progress callback and logging
            if progress_callback:
                progress_callback(frame_idx, total_frames)
            
            # Log progress every 5 seconds
            current_time = time.time()
            if current_time - last_log_time >= 5:
                elapsed = current_time - start_time
                fps_processing = frame_idx / elapsed if elapsed > 0 else 0
                progress_pct = (frame_idx / total_frames * 100) if total_frames > 0 else 0
                eta = (total_frames - frame_idx) / fps_processing if fps_processing > 0 else 0
                
                logger.info(f"[CV2] Progress: {frame_idx}/{total_frames} ({progress_pct:.1f}%) | "
                           f"Speed: {fps_processing:.1f} fps | ETA: {eta/60:.1f} min")
                last_log_time = current_time
        
        success = True
        
    except Exception as e:
        logger.error(f"[CV2] Error during processing: {e}")
        success = False
    finally:
        # Always release resources
        cap.release()
        out.release()
    
    total_time = time.time() - start_time
    logger.info(f"[CV2] Processed {written_frames} frames in {total_time:.1f}s ({written_frames/total_time:.1f} fps)")
    return success


def mux_video_audio_ffmpeg(
    compressed_video: Path,
    original_video: Path,
    output_path: Path
) -> bool:
    """
    Mux compressed video with original audio using FFmpeg.
    Returns True on success.
    """
    logger.info(f"[FFmpeg] Starting mux: video + audio → {output_path.name}")
    
    # Build FFmpeg command
    cmd = [
        'ffmpeg',
        '-y',  # Overwrite output
        '-i', str(compressed_video),  # Compressed video input
        '-i', str(original_video),   # Original for audio
        '-c:v', VIDEO_CODEC,
        '-b:v', VIDEO_BITRATE,
        '-preset', FFMPEG_PRESET,
        '-crf', str(FFMPEG_CRF),
        '-c:a', AUDIO_CODEC,
        '-b:a', AUDIO_BITRATE,
        '-map', '0:v:0',  # Video from compressed
        '-map', '1:a:0?', # Audio from original (optional)
        '-shortest',      # Match shortest input
        str(output_path)
    ]
    
    logger.info(f"[FFmpeg] Command: {' '.join(cmd[:10])} ...")  # Truncate for readability
    
    try:
        # Run FFmpeg with real-time progress output
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace',
            bufsize=1,
            universal_newlines=True
        )
        
        # Stream output in real-time
        last_line = ""
        for line in process.stdout:
            line = line.strip()
            if line:
                last_line = line
                # Only log important lines (speed, time, errors)
                if any(x in line for x in ['speed=', 'time=', 'size=', 'Error', 'error']):
                    logger.info(f"[FFmpeg] {line}")
        
        process.wait()
        
        if process.returncode == 0:
            logger.info(f"[FFmpeg] Mux completed successfully")
            return True
        else:
            logger.error(f"[FFmpeg] Failed with code {process.returncode}: {last_line}")
            return False
            
    except subprocess.CalledProcessError as e:
        logger.error(f"[FFmpeg] Error during mux: {e}")
        return False
    except Exception as e:
        logger.error(f"[FFmpeg] Unexpected error: {e}")
        return False


def convert_video_ffmpeg_only(
    input_path: Path,
    output_path: Optional[Path] = None
) -> bool:
    """
    Convert video using FFmpeg only (fast, reliable audio sync).
    Returns True on success.
    """
    if not check_ffmpeg():
        return False
    
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        return False
    
    if output_path is None:
        output_path = OUTPUT_DIR / f"{input_path.stem}.mp4"
    
    logger.info(f"=== Starting FFmpeg-only conversion: {input_path.name} ===")
    
    # FFmpeg command for direct conversion
    cmd = [
        'ffmpeg',
        '-y',
        '-i', str(input_path),
        '-vf', f'scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=decrease',
        '-r', str(TARGET_FPS),
        '-c:v', VIDEO_CODEC,
        '-b:v', VIDEO_BITRATE,
        '-preset', FFMPEG_PRESET,
        '-crf', str(FFMPEG_CRF),
        '-c:a', AUDIO_CODEC,
        '-b:a', AUDIO_BITRATE,
        '-movflags', '+faststart',
        str(output_path)
    ]
    
    logger.info(f"[FFmpeg] Command: ffmpeg -i {input_path.name} -vf scale=...")
    
    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace',
            bufsize=1,
            universal_newlines=True
        )
        
        for line in process.stdout:
            line = line.strip()
            if line and any(x in line for x in ['frame=', 'time=', 'size=', 'speed=']):
                logger.info(f"[FFmpeg] {line}")
        
        process.wait()
        
        if process.returncode != 0:
            logger.error(f"[FFmpeg] Failed with code {process.returncode}")
            return False
        
        # Get file sizes
        orig_size = input_path.stat().st_size / (1024 * 1024)
        new_size = output_path.stat().st_size / (1024 * 1024)
        reduction = (1 - new_size / orig_size) * 100 if orig_size > 0 else 0
        
        logger.info(f"=== Conversion complete ===")
        logger.info(f"Original: {orig_size:.1f} MB")
        logger.info(f"Compressed: {new_size:.1f} MB")
        logger.info(f"Reduction: {reduction:.1f}%")
        
        return True
        
    except Exception as e:
        logger.error(f"[FFmpeg] Error: {e}")
        return False


def convert_video(
    input_path: Path,
    output_path: Optional[Path] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    use_ffmpeg_only: bool = True
) -> bool:
    """
    Convert a single video file.
    By default uses FFmpeg-only for reliable audio sync.
    Set use_ffmpeg_only=False for CV2+FFmpeg pipeline (slower, frame-by-frame control).
    Returns True on success.
    """
    if not check_ffmpeg():
        return False
    
    # Use FFmpeg-only for reliable audio synchronization
    if use_ffmpeg_only:
        return convert_video_ffmpeg_only(input_path, output_path)
    
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        return False
    
    # Generate output filename if not provided
    if output_path is None:
        output_path = OUTPUT_DIR / f"{input_path.stem}.mp4"
    
    # Create temp file path
    temp_video = TEMP_DIR / f"temp_{input_path.stem}.mp4"
    
    try:
        # Step 1: Compress video with CV2 (no audio)
        logger.info(f"=== Starting conversion: {input_path.name} ===")
        
        success = compress_video_cv2(input_path, temp_video, progress_callback)
        if not success:
            logger.error("Video compression failed")
            return False
        
        # Step 2: Mux with audio using FFmpeg
        success = mux_video_audio_ffmpeg(temp_video, input_path, output_path)
        if not success:
            logger.error("Audio muxing failed")
            return False
        
        # Get file sizes for comparison
        orig_size = input_path.stat().st_size / (1024 * 1024)
        new_size = output_path.stat().st_size / (1024 * 1024)
        reduction = (1 - new_size / orig_size) * 100 if orig_size > 0 else 0
        
        logger.info(f"=== Conversion complete ===")
        logger.info(f"Original: {orig_size:.1f} MB")
        logger.info(f"Compressed: {new_size:.1f} MB")
        logger.info(f"Reduction: {reduction:.1f}%")
        
        return True
        
    except Exception as e:
        logger.error(f"Conversion error: {e}")
        return False
    finally:
        # Cleanup temp file with retry for Windows file locks
        if temp_video.exists():
            import time
            for _ in range(5):  # 5 retries
                try:
                    temp_video.unlink()
                    logger.info(f"Cleaned up temp file: {temp_video.name}")
                    break
                except PermissionError:
                    time.sleep(0.5)  # Wait for file to be released
                except Exception as e:
                    logger.warning(f"Could not delete temp file: {e}")
                    break


def scan_input_folder() -> list[Path]:
    """Scan input folder for video files."""
    from config import VIDEO_EXTENSIONS, INPUT_DIR
    
    videos = set()
    for ext in VIDEO_EXTENSIONS:
        videos.update(INPUT_DIR.glob(f"*{ext}"))
        videos.update(INPUT_DIR.glob(f"*{ext.upper()}"))
    
    return sorted(videos)
