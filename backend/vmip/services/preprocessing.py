"""Image preprocessing (spec 3.2 / Module B).

Non-destructive: the original asset is always retained; this produces a
processed PNG for the vectorization engine and records the parameters used.
Includes upload-safety validation (spec Module A / §14): signature sniffing,
dimension/pixel limits (decompression-bomb guard), orientation normalization.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import get_settings

# Magic-number signatures for accepted raster types (UP-003).
_SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"BM": "image/bmp",
    b"II*\x00": "image/tiff",
    b"MM\x00*": "image/tiff",
    b"RIFF": "image/webp",  # followed by WEBP at offset 8
}


@dataclass
class PreprocessParams:
    background: str = "preserve"   # 'preserve' | 'remove' | 'white'
    denoise: bool = False
    contrast_normalize: bool = False
    max_process_dimension: int = 2000


def sniff_mime(data: bytes) -> str | None:
    for sig, mime in _SIGNATURES.items():
        if data.startswith(sig):
            if mime == "image/webp" and data[8:12] != b"WEBP":
                continue
            return mime
    return None


def validate_upload(data: bytes, declared_mime: str | None = None) -> dict:
    """Server-side validation (UP-001..004, §14). Raises ValueError on reject."""
    settings = get_settings()
    if len(data) == 0:
        raise ValueError("Empty file.")
    if len(data) > settings.max_upload_bytes:
        raise ValueError(
            f"File exceeds maximum size of {settings.max_upload_bytes} bytes.")
    real_mime = sniff_mime(data)
    if real_mime is None:
        raise ValueError("Unsupported or corrupt image (signature not recognized).")
    if declared_mime and declared_mime.split(";")[0] != real_mime:
        # Extension/mime spoofing (UP-003): trust the signature, warn on mismatch.
        pass
    try:
        img = Image.open(io.BytesIO(data))
        img.verify()  # detect truncated/malformed images
        img = Image.open(io.BytesIO(data))
    except (UnidentifiedImageError, OSError) as e:
        raise ValueError(f"Could not decode image: {e}")
    w, h = img.size
    if w * h > settings.max_pixels:
        raise ValueError(
            f"Image pixel count {w*h} exceeds limit {settings.max_pixels} "
            "(decompression-bomb guard).")
    if max(w, h) > settings.max_dimension:
        raise ValueError(
            f"Image dimension {max(w,h)} exceeds limit {settings.max_dimension}.")
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    return {"mime": real_mime, "width": w, "height": h,
            "has_alpha": bool(has_alpha), "mode": img.mode}


def make_thumbnail(data: bytes, size: int = 320) -> bytes:
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img).convert("RGBA")
    img.thumbnail((size, size))
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _remove_background_flat(rgba: np.ndarray) -> np.ndarray:
    """Make the dominant border colour transparent (simple, safe heuristic)."""
    h, w = rgba.shape[:2]
    border = np.concatenate([
        rgba[0, :, :3], rgba[-1, :, :3], rgba[:, 0, :3], rgba[:, -1, :3]
    ]).reshape(-1, 3)
    bg = np.median(border, axis=0)
    dist = np.linalg.norm(rgba[:, :, :3].astype(int) - bg.astype(int), axis=2)
    mask = dist < 24
    rgba[mask, 3] = 0
    return rgba


def preprocess(data: bytes, params: PreprocessParams) -> tuple[bytes, dict]:
    """Return (processed_png_bytes, params_used)."""
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img).convert("RGBA")

    # Resize for processing (retain original separately — caller stores it).
    if max(img.size) > params.max_process_dimension:
        img.thumbnail((params.max_process_dimension, params.max_process_dimension))

    arr = np.array(img)

    if params.denoise:
        rgb = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
        rgb = cv2.bilateralFilter(rgb, 7, 50, 50)
        arr[:, :, :3] = cv2.cvtColor(rgb, cv2.COLOR_BGR2RGB)

    if params.contrast_normalize:
        lab = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
        arr[:, :, :3] = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2RGB)

    if params.background == "remove":
        arr = _remove_background_flat(arr)
    elif params.background == "white":
        white = np.ones_like(arr) * 255
        alpha = arr[:, :, 3:4] / 255.0
        arr[:, :, :3] = (arr[:, :, :3] * alpha + white[:, :, :3] * (1 - alpha)).astype(np.uint8)
        arr[:, :, 3] = 255

    out = io.BytesIO()
    Image.fromarray(arr, mode="RGBA").save(out, format="PNG")
    used = {
        "background": params.background,
        "denoise": params.denoise,
        "contrast_normalize": params.contrast_normalize,
        "processed_size": list(img.size),
    }
    return out.getvalue(), used
