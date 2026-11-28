import io
import shutil
import subprocess
import wave
from pathlib import Path

import pytest
from PIL import Image

from app.media.processing import normalize


def test_image_normalization(tmp_path: Path) -> None:
    raw = io.BytesIO()
    Image.new("RGB", (2400, 1200), "red").save(raw, format="JPEG")
    result = normalize(raw.getvalue(), "image", tmp_path)
    with Image.open(io.BytesIO(result)) as image:
        assert image.format == "WEBP"
        assert image.size == (1920, 960)


def test_heic_normalization(tmp_path: Path) -> None:
    raw = io.BytesIO()
    Image.new("RGB", (64, 64), "red").save(raw, format="HEIF")
    with Image.open(io.BytesIO(normalize(raw.getvalue(), "image", tmp_path))) as image:
        assert image.format == "WEBP"
        assert image.size == (64, 64)


def test_reject_active_content(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        normalize(b"<svg onload='alert(1)'/>", "image", tmp_path)
    with pytest.raises(ValueError):
        normalize(b"#EXTM3U", "video", tmp_path)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is required")
def test_audio_normalization(tmp_path: Path) -> None:
    raw = io.BytesIO()
    with wave.open(raw, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\x00\x00" * 16000)
    result = normalize(raw.getvalue(), "audio", tmp_path)
    assert result.startswith(b"ID3")


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is required")
def test_video_normalization(tmp_path: Path) -> None:
    original = tmp_path / "original.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=red:s=64x64:r=10",
            "-t",
            "1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(original),
        ],
        check=True,
        timeout=15,
    )
    result = normalize(original.read_bytes(), "video", tmp_path)
    assert result[4:8] == b"ftyp"
