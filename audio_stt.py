"""Audio download helpers and speech-to-text fallbacks for the request solver.

Adapted from n4n45h1/recaptcha-v2-audio-solver. The chain code passes the MP3
payload returned by Google's request endpoints directly to transcribe_mp3_bytes;
no browser is involved.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import imageio_ffmpeg

ALLOWED_HOSTS = frozenset({"www.google.com", "www.recaptcha.net"})
ALLOWED_PATHS = (
    "/recaptcha/api2/payload",
    "/recaptcha/api2/payload/audio.mp3",
    "/recaptcha/enterprise/payload",
    "/recaptcha/enterprise/payload/audio.mp3",
)
MAX_AUDIO_BYTES = 10 * 1024 * 1024

WORD_TO_DIGIT = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "oh": "0", "o": "0", "nought": "0", "for": "4", "won": "1",
}


class AudioError(RuntimeError):
    pass


def validate_audio_url(value: str) -> str:
    if not isinstance(value, str) or not value:
        raise AudioError("empty audio url")
    if any(ord(c) <= 32 or ord(c) == 127 for c in value) or "\\" in value:
        raise AudioError("invalid characters in audio url")
    parsed = urlsplit(value)
    if parsed.scheme != "https":
        raise AudioError("audio url must be https")
    if (parsed.hostname or "").lower() not in ALLOWED_HOSTS:
        raise AudioError(f"untrusted audio host: {parsed.hostname}")
    if parsed.username or parsed.password or parsed.port not in (None, 443) or parsed.fragment:
        raise AudioError("untrusted audio url form")
    if parsed.path not in ALLOWED_PATHS:
        raise AudioError(f"untrusted audio path: {parsed.path}")
    return value


def ffmpeg_path() -> str:
    try:
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        found = shutil.which("ffmpeg")
        if not found:
            raise AudioError("ffmpeg is required for audio conversion")
        return found


def mp3_to_wav(mp3: Path, wav: Path) -> None:
    cmd = [
        ffmpeg_path(), "-y", "-i", str(mp3), "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le", str(wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0 or not wav.is_file() or wav.stat().st_size == 0:
        raise AudioError(f"ffmpeg mp3 decode failed: {proc.stderr[-500:]}")


def wav_to_flac(wav: Path) -> bytes:
    out = wav.with_suffix(".flac")
    cmd = [ffmpeg_path(), "-y", "-i", str(wav), "-c:a", "flac", "-ar", "16000", "-ac", "1", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0 or not out.is_file():
        raise AudioError(f"ffmpeg flac encode failed: {proc.stderr[-500:]}")
    return out.read_bytes()


def recognize_google_flac(flac_bytes: bytes, sample_rate: int, language: str, timeout: int = 15) -> str:
    from speech_recognition.recognizers.google import ENDPOINT, OutputParser, create_request_builder

    builder = create_request_builder(endpoint=ENDPOINT, key=None, language=language, filter_level=0)
    request = Request(
        builder.build_url(),
        data=flac_bytes,
        headers={"Content-Type": f"audio/x-flac; rate={sample_rate}"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            response_text = response.read().decode("utf-8", errors="ignore")
    except Exception as exc:
        raise AudioError(f"speech service error: {exc}") from exc
    try:
        return OutputParser(show_all=False, with_confidence=False).parse(response_text)
    except Exception as exc:
        raise AudioError("speech recognition heard nothing") from exc


def normalize_answer(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower().strip())
    parts = [part for part in cleaned.split() if part]
    mapped = [WORD_TO_DIGIT.get(part, part) for part in parts]
    joined = "".join(mapped)
    if re.fullmatch(r"\d+", joined) and len(joined) >= 4:
        return joined
    digits = "".join(part for part in mapped if re.fullmatch(r"\d", part))
    if len(digits) >= 4:
        return digits
    return " ".join(parts)


def transcribe_mp3_bytes(data: bytes, lang: str = "en-US") -> tuple[str, str]:
    if len(data) > MAX_AUDIO_BYTES:
        raise AudioError("audio too large")
    if len(data) < 200:
        raise AudioError("audio payload too small")
    work = Path(tempfile.mkdtemp(prefix="rc-audio-"))
    try:
        mp3 = work / "challenge.mp3"
        wav = work / "challenge.wav"
        mp3.write_bytes(data)
        mp3_to_wav(mp3, wav)
        flac = wav_to_flac(wav)
        last_error: Exception | None = None
        for language in dict.fromkeys((lang, "en-US")):
            try:
                raw = recognize_google_flac(flac, 16000, language)
                return raw, normalize_answer(raw)
            except AudioError as exc:
                last_error = exc
        raise AudioError("speech recognition heard nothing") from last_error
    finally:
        shutil.rmtree(work, ignore_errors=True)


def transcribe_mp3_path(path: str | Path, lang: str = "en-US") -> tuple[str, str]:
    return transcribe_mp3_bytes(Path(path).read_bytes(), lang)
