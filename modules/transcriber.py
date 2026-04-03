"""
transcriber.py — Whisper API transcription with large-file chunking.

OpenAI Whisper API hard limit: 25 MB per request.

Strategy for large / video files:
  1. Use ffmpeg subprocess to extract ONLY the audio track at 64 kbps MP3.
     A 7 GB video becomes a ~21 MB audio file — no RAM loading of the video.
  2. If the extracted audio is still > 20 MB (very long content), use ffmpeg
     to split it into time-based chunks — again, no full-file RAM loading.
  3. Transcribe each chunk with Whisper, offsetting segment timestamps.
  4. Merge all segments into a single transcript object.
"""

import os
import math
import shutil
import subprocess
from openai import OpenAI


# ---------------------------------------------------------------------------
# FFmpeg path resolution — hardcoded so Streamlit subprocess never needs PATH
# ---------------------------------------------------------------------------

def _find_ffmpeg() -> tuple[str, str]:
    """Return (ffmpeg_path, ffprobe_path) from known locations."""
    # imageio_ffmpeg bundled binary (always present after pip install moviepy)
    ffmpeg_bin = None
    try:
        import imageio_ffmpeg
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass

    # Prefer system Homebrew — it also has ffprobe (imageio_ffmpeg does not)
    for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if os.path.isfile(p):
            ffmpeg_bin = p
            break

    ffprobe_bin = None
    for p in ("/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe"):
        if os.path.isfile(p):
            ffprobe_bin = p
            break

    return ffmpeg_bin or "ffmpeg", ffprobe_bin or "ffprobe"


_FFMPEG_BIN, _FFPROBE_BIN = _find_ffmpeg()

# Keep pydub happy too (used nowhere for large files, but imported elsewhere)
try:
    from pydub import AudioSegment
    AudioSegment.converter = _FFMPEG_BIN
    AudioSegment.ffprobe   = _FFPROBE_BIN
except Exception:
    pass

print(f"[transcriber] FFmpeg : {_FFMPEG_BIN}")
print(f"[transcriber] FFprobe: {_FFPROBE_BIN}")


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CHUNK_LIMIT_BYTES = 20 * 1024 * 1024   # 20 MB — safe below 25 MB API cap
WHISPER_MODEL     = "whisper-1"
AUDIO_BITRATE     = "48k"              # 48 kbps MP3 — fine for speech, ~15 MB/hr


# ---------------------------------------------------------------------------
# FFmpeg helpers (no RAM loading of the source file)
# ---------------------------------------------------------------------------

def _probe_duration(file_path: str) -> float:
    """Return file duration in seconds using ffprobe."""
    result = subprocess.run(
        [_FFPROBE_BIN, "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", file_path],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


def _extract_audio(source_path: str, dest_path: str) -> None:
    """
    Extract the audio track from any video/audio file to a small MP3.
    Uses ffmpeg stream copy where possible — very fast, no re-encode of video.
    """
    print(f"[transcriber] Extracting audio → {dest_path}")
    subprocess.run(
        [_FFMPEG_BIN, "-y", "-i", source_path,
         "-vn",                        # drop video
         "-ar", "16000",               # 16 kHz sample rate (Whisper optimal)
         "-ac", "1",                   # mono
         "-b:a", AUDIO_BITRATE,
         dest_path],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    size_mb = os.path.getsize(dest_path) / 1_048_576
    print(f"[transcriber] Audio extracted: {size_mb:.1f} MB")


def _split_audio_chunk(source_path: str, dest_path: str,
                        start_s: float, duration_s: float) -> None:
    """Cut a time slice from an audio file using ffmpeg — no full-file load."""
    subprocess.run(
        [_FFMPEG_BIN, "-y",
         "-ss", str(start_s),          # seek BEFORE -i for speed
         "-i", source_path,
         "-t", str(duration_s),
         "-c", "copy",                 # copy stream bits, no re-encode
         dest_path],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _chunk_duration_seconds() -> float:
    """Max seconds of 64 kbps audio that fit in CHUNK_LIMIT_BYTES."""
    bitrate_bps = int(AUDIO_BITRATE.rstrip("k")) * 1000
    return (CHUNK_LIMIT_BYTES * 8) / bitrate_bps   # ≈ 2621 s ≈ 43 min


# ---------------------------------------------------------------------------
# Whisper API call
# ---------------------------------------------------------------------------

def _transcribe_file(client: OpenAI, file_path: str) -> dict:
    """Send a single audio file to Whisper and return verbose_json dict."""
    size_mb = os.path.getsize(file_path) / 1_048_576
    print(f"[transcriber] Sending to Whisper: {file_path} ({size_mb:.1f} MB)")
    with open(file_path, "rb") as f:
        response = client.audio.transcriptions.create(
            model=WHISPER_MODEL,
            file=f,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )
    return response.model_dump()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _seconds_to_hms(seconds: float) -> str:
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def _build_result(segments: list[dict], text: str, duration: float) -> dict:
    clean = []
    for seg in segments:
        clean.append({
            "id":        seg.get("id", 0),
            "start":     seg.get("start", 0.0),
            "end":       seg.get("end", 0.0),
            "text":      seg.get("text", "").strip(),
            "start_hms": _seconds_to_hms(seg.get("start", 0.0)),
            "end_hms":   _seconds_to_hms(seg.get("end", 0.0)),
        })
    return {"text": text, "segments": clean, "duration": duration}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def transcribe(file_path: str, api_key: str, progress_callback=None) -> dict:
    """
    Transcribe any audio or video file using OpenAI Whisper.

    For large / video files the function:
      - Extracts only the audio track via ffmpeg (no RAM loading of video)
      - Splits into ≤20 MB chunks via ffmpeg if the audio is still too big
      - Transcribes each chunk, correcting timestamps for position in file
      - Returns a merged transcript with accurate segment-level timestamps

    Parameters
    ----------
    file_path : str       Path to the source media file.
    api_key   : str       OpenAI API key.
    progress_callback     Called with (current_chunk, total_chunks).

    Returns
    -------
    dict  keys: "text", "segments" (with start_hms / end_hms), "duration"
    """
    client     = OpenAI(api_key=api_key)
    temp_dir   = "/tmp/clipitpro_chunks"
    os.makedirs(temp_dir, exist_ok=True)

    try:
        # ------------------------------------------------------------------ #
        # Step 1: Extract audio (fast ffmpeg copy — no video RAM loading)     #
        # ------------------------------------------------------------------ #
        audio_path = os.path.join(temp_dir, "_audio_extracted.mp3")
        _extract_audio(file_path, audio_path)

        audio_size = os.path.getsize(audio_path)
        total_duration = _probe_duration(audio_path)
        print(f"[transcriber] Extracted audio: {audio_size/1_048_576:.1f} MB, "
              f"duration: {_seconds_to_hms(total_duration)}")

        # ------------------------------------------------------------------ #
        # Step 2: Transcribe directly if small enough, else chunk             #
        # ------------------------------------------------------------------ #
        if audio_size <= CHUNK_LIMIT_BYTES:
            print("[transcriber] Audio fits in one Whisper request — transcribing directly.")
            if progress_callback:
                progress_callback(1, 1)
            raw = _transcribe_file(client, audio_path)
            return _build_result(
                raw.get("segments", []),
                raw.get("text", ""),
                raw.get("duration", total_duration),
            )

        # --- Chunked path ---
        chunk_dur   = _chunk_duration_seconds()
        num_chunks  = math.ceil(total_duration / chunk_dur)
        print(f"[transcriber] Audio too large — splitting into {num_chunks} chunk(s) "
              f"of ~{chunk_dur/60:.0f} min each.")

        all_segments:    list[dict] = []
        full_text_parts: list[str]  = []
        seg_id_offset = 0

        for i in range(num_chunks):
            start_s    = i * chunk_dur
            duration_s = min(chunk_dur, total_duration - start_s)
            chunk_path = os.path.join(temp_dir, f"chunk_{i:03d}.mp3")

            print(f"[transcriber] Chunk {i+1}/{num_chunks}: "
                  f"{_seconds_to_hms(start_s)} → "
                  f"{_seconds_to_hms(start_s + duration_s)}")

            _split_audio_chunk(audio_path, chunk_path, start_s, duration_s)

            if progress_callback:
                progress_callback(i + 1, num_chunks)

            raw = _transcribe_file(client, chunk_path)

            for seg in raw.get("segments", []):
                adj = dict(seg)
                adj["id"]    = seg_id_offset + seg["id"]
                adj["start"] = seg["start"] + start_s
                adj["end"]   = seg["end"]   + start_s
                all_segments.append(adj)

            seg_id_offset += len(raw.get("segments", []))
            full_text_parts.append(raw.get("text", "").strip())
            os.remove(chunk_path)

        return _build_result(all_segments, " ".join(full_text_parts), total_duration)

    finally:
        # Always clean up temp audio/chunks — original video is untouched
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            print(f"[transcriber] Cleaned up: {temp_dir}")


def format_transcript_for_llm(transcript: dict) -> str:
    """Format transcript into timestamped lines for the LLM."""
    lines = []
    for seg in transcript["segments"]:
        lines.append(f"[{seg['start_hms']} → {seg['end_hms']}] {seg['text']}")
    return "\n".join(lines)
