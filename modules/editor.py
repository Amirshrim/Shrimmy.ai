"""
editor.py — Automated clip cutting using moviepy.

Cuts the original media file into individual clips based on the AI-provided
start/end timestamps. Each clip is saved as an MP4 (video) or MP3 (audio-only).
"""

import os
import re
from typing import Optional

# ---------------------------------------------------------------------------
# FFmpeg path — point moviepy at the correct binary before importing clips.
# moviepy uses imageio_ffmpeg by default, but we pin it explicitly so it
# never falls back to a missing system PATH entry.
# ---------------------------------------------------------------------------

def _resolve_ffmpeg() -> str:
    """Return the best available ffmpeg binary path."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if os.path.isfile(p):
            return p
    return "ffmpeg"   # PATH fallback

_FFMPEG_BIN = _resolve_ffmpeg()

# Set moviepy's ffmpeg binary before any clip is loaded
import moviepy.config as _mpy_conf
_mpy_conf.FFMPEG_BINARY = _FFMPEG_BIN
print(f"[editor] FFmpeg: {_FFMPEG_BIN}")

# moviepy import — handle both v1 and v2 API
try:
    from moviepy.editor import VideoFileClip, AudioFileClip
    MOVIEPY_V2 = False
except ImportError:
    from moviepy import VideoFileClip, AudioFileClip
    MOVIEPY_V2 = True


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".wmv"}


def _is_audio_only(file_path: str) -> bool:
    ext = os.path.splitext(file_path)[1].lower()
    return ext in AUDIO_EXTENSIONS


def _safe_filename(text: str, max_len: int = 50) -> str:
    """Sanitize a string to be a safe filename."""
    safe = re.sub(r"[^\w\s-]", "", text)
    safe = re.sub(r"[\s]+", "_", safe).strip("_")
    return safe[:max_len]


def _add_padding(start: float, end: float, duration: float, pad: float = 0.5) -> tuple[float, float]:
    """Add a small padding around the clip without going out of bounds."""
    return max(0.0, start - pad), min(duration, end + pad)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def cut_clips(
    source_path: str,
    highlights: list[dict],
    output_dir: str = "output",
    padding_seconds: float = 0.5,
    progress_callback=None,
) -> list[dict]:
    """
    Cut a set of clips from the source media file.

    Parameters
    ----------
    source_path : str
        Path to the original audio or video file.
    highlights : list[dict]
        Each dict must have: rank, headline, start_seconds, end_seconds.
    output_dir : str
        Directory where clips will be written.
    padding_seconds : float
        Extra seconds to include before/after each clip boundary.
    progress_callback : callable, optional
        Called with (current, total) after each clip is cut.

    Returns
    -------
    list[dict]
        The input highlights list, enriched with a "clip_path" key for each entry.
    """
    os.makedirs(output_dir, exist_ok=True)
    audio_only = _is_audio_only(source_path)
    total = len(highlights)

    print(f"[editor] Cutting {total} clip(s) from: {source_path}")
    print(f"[editor] Mode: {'audio-only' if audio_only else 'video'}")

    # Load the source file once and reuse across clips
    if audio_only:
        source_clip = AudioFileClip(source_path)
        file_duration = source_clip.duration
    else:
        source_clip = VideoFileClip(source_path)
        file_duration = source_clip.duration

    enriched = []

    for i, highlight in enumerate(highlights):
        rank      = highlight.get("rank", i + 1)
        headline  = highlight.get("headline", f"Highlight_{rank}")
        start_s   = highlight.get("start_seconds", 0.0)
        end_s     = highlight.get("end_seconds", 0.0)

        # Clamp and pad
        start_s, end_s = _add_padding(start_s, end_s, file_duration, padding_seconds)

        if end_s <= start_s:
            print(f"[editor] Skipping clip {rank}: invalid time range "
                  f"({start_s:.1f}s → {end_s:.1f}s)")
            enriched.append({**highlight, "clip_path": None})
            continue

        safe_name = _safe_filename(headline)
        ext       = ".mp3" if audio_only else ".mp4"
        filename  = f"{rank:02d}_{safe_name}{ext}"
        out_path  = os.path.join(output_dir, filename)

        print(f"[editor] [{i+1}/{total}] {highlight.get('start_time')} → "
              f"{highlight.get('end_time')}  |  {filename}")

        try:
            # moviepy v2 renamed subclip() → subclipped(); support both
            if hasattr(source_clip, "subclipped"):
                subclip = source_clip.subclipped(start_s, end_s)
            else:
                subclip = source_clip.subclip(start_s, end_s)  # moviepy v1

            if audio_only:
                subclip.write_audiofile(out_path, logger=None)
            else:
                subclip.write_videofile(
                    out_path,
                    codec="libx264",
                    audio_codec="aac",
                    logger=None,
                    temp_audiofile=os.path.join(output_dir, f"_tmp_audio_{rank}.m4a"),
                )

            subclip.close()
            size_mb = os.path.getsize(out_path) / 1_048_576
            print(f"[editor]   → Saved ({size_mb:.2f} MB): {out_path}")
            enriched.append({**highlight, "clip_path": os.path.abspath(out_path)})

        except Exception as exc:
            print(f"[editor] ERROR cutting clip {rank}: {exc}")
            enriched.append({**highlight, "clip_path": None, "clip_error": str(exc)})

        if progress_callback:
            progress_callback(i + 1, total)

    source_clip.close()
    print(f"[editor] Done. {sum(1 for h in enriched if h.get('clip_path'))} clips saved.")
    return enriched
