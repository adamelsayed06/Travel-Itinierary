"""
Whisper-based fallback transcription for videos that have no captions.
Only invoked when yt-dlp returns no subtitle text.
"""
import tempfile
from pathlib import Path

import whisper
import yt_dlp

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = whisper.load_model("base")
    return _model


def transcribe_from_url(video_url: str) -> str | None:
    """
    Download audio for a single video and run Whisper STT on it.
    Returns the transcript text, or None if extraction fails.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        audio_path = Path(tmpdir) / "audio.mp3"

        ydl_opts = {
            "quiet": True,
            "format": "bestaudio/best",
            "outtmpl": str(audio_path.with_suffix("")),
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "64",
                }
            ],
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([video_url])
        except Exception:
            return None

        # yt-dlp appends .mp3
        if not audio_path.exists():
            return None

        try:
            result = _get_model().transcribe(str(audio_path), fp16=False)
            return result.get("text", "").strip() or None
        except Exception:
            return None
