"""Thumbnail generation and EXIF capture-datetime extraction.

Handles common image formats via Pillow, HEIC/HEIF via pillow-heif (if
installed), and RAW files via an embedded preview (rawpy) or the embedded
EXIF thumbnail (exifread) as fallbacks.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

from PIL import Image

from constants import RAW_EXTS

# Optional HEIC/HEIF support.
try:
    import pillow_heif  # type: ignore

    pillow_heif.register_heif_opener()
    _HEIF_OK = True
except Exception:  # pragma: no cover - optional dependency
    _HEIF_OK = False

# Optional RAW decoding.
try:
    import rawpy  # type: ignore

    _RAWPY_OK = True
except Exception:  # pragma: no cover - optional dependency
    _RAWPY_OK = False

# Optional EXIF reader (fallback for datetime, esp. RAW).
try:
    import logging as _logging

    import exifread  # type: ignore

    # exifread logs a warning for every file without EXIF; keep it quiet.
    _logging.getLogger("exifread").setLevel(_logging.ERROR)
    _EXIFREAD_OK = True
except Exception:  # pragma: no cover - optional dependency
    _EXIFREAD_OK = False


# EXIF datetime formats seen in the wild: "YYYY:MM:DD HH:MM:SS".
_EXIF_DT_FMT = "%Y:%m:%d %H:%M:%S"


def _ext(path: str) -> str:
    return os.path.splitext(path)[1].lower().lstrip(".")


def _format_dt(raw: str) -> Optional[str]:
    raw = raw.strip()
    if not raw:
        return None
    try:
        dt = datetime.strptime(raw, _EXIF_DT_FMT)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        # Return the raw value if it is present but oddly formatted.
        return raw or None


def get_datetime(path: str) -> Optional[str]:
    """Return the capture datetime as 'YYYY-MM-DD HH:MM:SS', or None."""
    # 1) Pillow EXIF (works for JPEG/TIFF and HEIC via pillow-heif).
    try:
        with Image.open(path) as img:
            exif = img.getexif()
            if exif:
                # 36867 DateTimeOriginal, 36868 DateTimeDigitized, 306 DateTime
                for tag in (36867, 36868, 306):
                    val = exif.get(tag)
                    if val:
                        formatted = _format_dt(str(val))
                        if formatted:
                            return formatted
    except Exception:
        pass

    # 2) exifread fallback (handles many RAW formats).
    if _EXIFREAD_OK:
        try:
            with open(path, "rb") as fh:
                tags = exifread.process_file(
                    fh, details=False, stop_tag="EXIF DateTimeOriginal"
                )
            for key in (
                "EXIF DateTimeOriginal",
                "EXIF DateTimeDigitized",
                "Image DateTime",
            ):
                if key in tags:
                    formatted = _format_dt(str(tags[key]))
                    if formatted:
                        return formatted
        except Exception:
            pass

    return None


def _load_image(path: str) -> Optional[Image.Image]:
    """Load an image as a PIL RGB image, decoding RAW when needed."""
    ext = _ext(path)

    if ext in RAW_EXTS:
        if _RAWPY_OK:
            try:
                with rawpy.imread(path) as raw:
                    try:
                        thumb = raw.extract_thumb()
                        data = thumb.data
                        # A JPEG thumbnail comes back as raw bytes; a bitmap
                        # thumbnail comes back as an array-like (ndarray).
                        if isinstance(data, (bytes, bytearray)):
                            import io

                            return Image.open(io.BytesIO(data)).convert("RGB")
                        import numpy as np

                        return Image.fromarray(np.asarray(data)).convert("RGB")
                    except Exception:
                        rgb = raw.postprocess()
                        return Image.fromarray(rgb).convert("RGB")
            except Exception:
                pass
        # exifread embedded thumbnail fallback.
        if _EXIFREAD_OK:
            try:
                with open(path, "rb") as fh:
                    tags = exifread.process_file(fh, details=True)
                jpeg = tags.get("JPEGThumbnail")
                if jpeg:
                    import io

                    return Image.open(io.BytesIO(jpeg)).convert("RGB")
            except Exception:
                pass
        return None

    try:
        img = Image.open(path)
        return img.convert("RGB")
    except Exception:
        return None


def make_thumbnail(src: str, out_path: str, max_px: int = 500) -> Optional[tuple[int, int]]:
    """Create a thumbnail PNG at ``out_path``.

    Returns (width, height) of the generated thumbnail, or None on failure.
    """
    img = _load_image(src)
    if img is None:
        return None
    try:
        img = _apply_orientation(img)
        img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
        img.save(out_path, "PNG")
        return img.size
    except Exception:
        return None


def _apply_orientation(img: Image.Image) -> Image.Image:
    """Rotate/flip according to the EXIF orientation tag."""
    try:
        exif = img.getexif()
        orientation = exif.get(274)  # Orientation
        if orientation == 3:
            img = img.rotate(180, expand=True)
        elif orientation == 6:
            img = img.rotate(270, expand=True)
        elif orientation == 8:
            img = img.rotate(90, expand=True)
    except Exception:
        pass
    return img
