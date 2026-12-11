# -*- coding: utf-8 -*-
"""
Video-Aufbereitung (FFmpeg) fuer Instagram Reels & Pinterest Video-Pins (9:16 = 1080x1920).
"""
import os
import subprocess
from typing import Optional


def convert_to_reel_mp4(
    src_video: str,
    out_mp4: str,
    max_seconds: int = 58,
) -> Optional[str]:
    """
    Konvertiert .MOV/.MP4 in ein Meta- & Pinterest-konformes 1080x1920 H.264 MP4 (< 45 MB)
    mit weichem Flyer-Mint-Hintergrund falls das Ausgangsvideo nicht exakt 9:16 ist.
    """
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    # 1080x1920 mit warmem Mint-Hintergrund #5DA89F, Video sauber mittig eingepasst
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#5DA89F,"
        "format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y",
        "-i", src_video,
        "-t", str(max_seconds),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-movflags", "+faststart",
        out_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(out_mp4):
        return None
    return out_mp4


def extract_preview_frame(src_video: str, out_jpg: str) -> Optional[str]:
    os.makedirs(os.path.dirname(out_jpg), exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-ss", "00:00:01",
        "-i", src_video,
        "-frames:v", "1",
        "-q:v", "2",
        out_jpg,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(out_jpg):
        return out_jpg
    return None
