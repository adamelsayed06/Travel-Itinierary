"""
Fetches videos and captions from a public TikTok or Instagram URL using yt-dlp.
"""
import re
import tempfile
from pathlib import Path
from typing import Literal

import yt_dlp


Platform = Literal["tiktok", "instagram"]

TIKTOK_PATTERN = re.compile(r"https?://(www\.|vm\.)?tiktok\.com/")
INSTAGRAM_PATTERN = re.compile(r"https?://(www\.)?instagram\.com/")


def detect_platform(url: str) -> Platform:
    if TIKTOK_PATTERN.match(url):
        return "tiktok"
    if INSTAGRAM_PATTERN.match(url):
        return "instagram"
    raise ValueError(f"Unsupported URL — must be a TikTok or Instagram link: {url}")


def fetch_videos(url: str) -> list[dict]:
    """
    Returns a list of dicts with keys: url, title, transcript, raw_metadata.
    Captions are extracted in-process; no video files are written to disk.
    """
    results = []

    with tempfile.TemporaryDirectory() as tmpdir:
        ydl_opts = {
            "quiet": True,
            "extract_flat": False,
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitlesformat": "vtt",
            "subtitleslangs": ["en", "en-US"],
            "outtmpl": str(Path(tmpdir) / "%(id)s.%(ext)s"),
            "ignoreerrors": True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        if info is None:
            return results

        entries = info.get("entries") or [info]

        for entry in entries:
            if entry is None:
                continue

            video_url = entry.get("webpage_url") or entry.get("url", "")
            title = entry.get("title", "")
            video_id = entry.get("id", "")

            raw_metadata = {
                "id": video_id,
                "description": entry.get("description"),
                "uploader": entry.get("uploader"),
                "duration": entry.get("duration"),
                "view_count": entry.get("view_count"),
                "like_count": entry.get("like_count"),
                "tags": entry.get("tags"),
                "location": entry.get("location"),
            }

            # Try to read caption file written by yt-dlp
            transcript = _read_vtt_file(tmpdir, video_id)

            results.append(
                {
                    "url": video_url,
                    "title": title,
                    "transcript": transcript,
                    "raw_metadata": raw_metadata,
                }
            )

    return results


def _read_vtt_file(tmpdir: str, video_id: str) -> str | None:
    """Find and parse the VTT subtitle file yt-dlp wrote for this video."""
    tmp = Path(tmpdir)
    candidates = list(tmp.glob(f"{video_id}*.vtt"))
    if not candidates:
        return None
    return _parse_vtt(candidates[0].read_text(encoding="utf-8"))


def _parse_vtt(vtt_text: str) -> str:
    """Strip VTT timestamps and metadata, returning plain transcript text."""
    lines = vtt_text.splitlines()
    text_lines = []
    skip_next = False

    for line in lines:
        line = line.strip()
        # Skip header, blank lines, cue identifiers, and timestamp lines
        if not line or line.startswith("WEBVTT") or line.startswith("NOTE") or "-->" in line:
            skip_next = False
            continue
        # Skip numeric cue identifiers
        if line.isdigit():
            continue
        text_lines.append(line)

    # Deduplicate consecutive identical lines (common in auto-captions)
    deduped = []
    for line in text_lines:
        if not deduped or line != deduped[-1]:
            deduped.append(line)

    return " ".join(deduped)
