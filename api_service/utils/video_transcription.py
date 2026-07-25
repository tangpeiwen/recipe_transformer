import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from openai import OpenAI

LOGGER = logging.getLogger(__name__)


def transcribe_video_url(video_url: Optional[str]) -> Optional[str]:
    """Download a video URL and transcribe it with OpenAI."""
    if not video_url:
        return None

    provider = os.getenv("TRANSCRIPTION_PROVIDER", "openai").strip().lower()
    if provider in {"", "none", "off", "false"}:
        LOGGER.info("Video transcription skipped; TRANSCRIPTION_PROVIDER is disabled")
        return None
    if provider != "openai":
        LOGGER.warning(f"Unsupported transcription provider: {provider}")
        return None

    try:
        video_path = _download_media_to_temp(video_url)
        audio_path = None
        try:
            audio_path = _extract_audio_to_temp(video_path)
            return _transcribe_with_openai(audio_path or video_path)
        finally:
            if audio_path:
                audio_path.unlink(missing_ok=True)
            video_path.unlink(missing_ok=True)
    except Exception as e:
        LOGGER.error(f"Video transcription failed: {e}", exc_info=True)
        return None


def _download_media_to_temp(media_url: str) -> Path:
    max_mb = int(os.getenv("VIDEO_TRANSCRIPTION_MAX_MB", "100"))
    max_bytes = max_mb * 1024 * 1024
    suffix = Path(urlparse(media_url).path).suffix or ".mp4"

    with requests.get(media_url, stream=True, timeout=60) as response:
        response.raise_for_status()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            downloaded = 0
            temp_path = Path(temp_file.name)
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                downloaded += len(chunk)
                if downloaded > max_bytes:
                    raise ValueError(f"Video is larger than VIDEO_TRANSCRIPTION_MAX_MB={max_mb}")
                temp_file.write(chunk)

    LOGGER.info(f"Downloaded video for transcription: {temp_path}")
    return temp_path


def _extract_audio_to_temp(media_path: Path) -> Optional[Path]:
    suffix = media_path.suffix.lower()
    if suffix in {".mp3", ".m4a", ".wav", ".webm", ".mpga", ".mpeg"}:
        return media_path

    audio_path = Path(tempfile.NamedTemporaryFile(delete=False, suffix=".mp3").name)
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(media_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        "32k",
        str(audio_path),
    ]

    try:
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=120)
        LOGGER.info(f"Extracted audio for transcription: {audio_path}")
        return audio_path
    except Exception as e:
        audio_path.unlink(missing_ok=True)
        LOGGER.warning(f"Audio extraction failed; falling back to original media: {e}")
        return None


def _transcribe_with_openai(media_path: Path) -> Optional[str]:
    api_key = os.getenv("OPENAI_API_KEY_AUDIO")
    if not api_key:
        LOGGER.warning("Video transcription skipped; OPENAI_API_KEY_AUDIO is not configured")
        return None

    base_url = os.getenv("OPENAI_TRANSCRIPTION_BASE_URL", "https://api.tu-zi.com/v1")

    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    client = OpenAI(**client_kwargs)
    model = os.getenv("OPENAI_TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe")
    with media_path.open("rb") as media_file:
        transcript = client.audio.transcriptions.create(
            model=model,
            file=media_file,
        )

    text = _extract_transcript_text(transcript)
    if text:
        LOGGER.info(f"Transcribed video with OpenAI {model}: {len(text)} chars")
        return text.strip()

    LOGGER.warning("OpenAI transcription returned no text")
    return None


def _extract_transcript_text(transcript) -> Optional[str]:
    text = getattr(transcript, "text", None)
    if not text and isinstance(transcript, str):
        text = transcript
    if not text and isinstance(transcript, dict):
        text = transcript.get("text")
    return text
