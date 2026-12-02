import io
import os
import subprocess
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from PIL import Image, ImageOps

if TYPE_CHECKING:
    # pillow-heif leaves **kwargs untyped. We register with the default options.
    def register_heif_opener() -> None: ...
else:
    from pillow_heif import register_heif_opener

Kind = Literal["image", "audio", "video"]
LIMITS: dict[Kind, int] = {"image": 10 * 1024**2, "audio": 20 * 1024**2, "video": 50 * 1024**2}
MIMES: dict[Kind, str] = {"image": "image/webp", "audio": "audio/mpeg", "video": "video/mp4"}

register_heif_opener()
Image.MAX_IMAGE_PIXELS = 24_000_000


def normalize_image(raw: bytes) -> bytes:
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(
            io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP", "GIF", "AVIF", "HEIF"]
        ) as source:
            source.load()
            image = ImageOps.exif_transpose(source).convert("RGBA")
            image.thumbnail((1920, 1920))
            image.info.clear()
            result = io.BytesIO()
            image.save(result, format="WEBP", quality=85, method=4)
            return result.getvalue()


def demuxer(raw: bytes, kind: Kind) -> str:
    if kind == "audio":
        if raw.startswith(b"ID3") or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
            return "mp3"
        if raw.startswith(b"RIFF") and raw[8:12] == b"WAVE":
            return "wav"
        if raw.startswith(b"OggS"):
            return "ogg"
    if raw[4:8] == b"ftyp":
        return "mov"
    if raw.startswith(b"\x1a\x45\xdf\xa3"):
        return "matroska"
    raise ValueError("Unsupported container")


def normalize(raw: bytes, kind: Kind, directory: Path) -> bytes:
    if not raw or len(raw) > LIMITS[kind]:
        raise ValueError("Invalid input size")
    if kind == "image":
        result = normalize_image(raw)
    else:
        fmt = demuxer(raw, kind)
        source, target = directory / "input", directory / "output"
        source.write_bytes(raw)
        base = [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-max_alloc",
            "67108864",
            "-threads",
            "2",
            "-protocol_whitelist",
            "file,pipe",
            "-f",
            fmt,
        ]
        if fmt == "mov":
            base += ["-enable_drefs", "0", "-use_absolute_path", "0"]
        base += [
            "-i",
            str(source),
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-t",
            "120",
            "-threads",
            "2",
        ]
        if kind == "audio":
            args = ["-map", "0:a:0", "-vn", "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3"]
        else:
            args = [
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-vf",
                "scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2",
                "-filter_threads",
                "1",
                "-r",
                "30",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "25",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-movflags",
                "+faststart",
                "-f",
                "mp4",
            ]
        subprocess.run(
            base + args + ["-fs", str(LIMITS[kind]), str(target)],
            check=True,
            timeout=60,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={
                key: value
                for key, value in os.environ.items()
                if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG"}
            },
        )
        result = target.read_bytes()
    if not result or len(result) > LIMITS[kind]:
        raise ValueError("Invalid output size")
    return result
